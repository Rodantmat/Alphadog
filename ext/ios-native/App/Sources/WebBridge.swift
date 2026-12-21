import SwiftUI
import WebKit
import VisionKit
import Vision
import PhotosUI

/// Generic native capabilities for server-delivered screens (the app is a thin shell: screens and logic update from the server, no reinstall).
/// Protocol: page -> native `webkit.messageHandlers.native.postMessage({id, cmd, ...})`; native -> page `window.__nativeReply(id, json)`.
/// Commands: info, ocr {source: "camera"|"library"}, haptic {style}, done, close.
enum LabelOCR {
    struct Line: Codable { var t: String; var x: Double; var y: Double; var w: Double; var h: Double }

    /// On-device text reading (Apple Vision, Spanish + English). Boxes are normalised, top-left origin, centre-based.
    static func read(_ image: UIImage) async -> [Line] {
        guard let cg = image.cgImage else { return [] }
        return await withCheckedContinuation { cont in
            DispatchQueue.global(qos: .userInitiated).async {
                let req = VNRecognizeTextRequest()
                req.recognitionLevel = .accurate
                req.usesLanguageCorrection = false          // numbers and units must not be "corrected"
                req.recognitionLanguages = ["es-ES", "en-US"]
                req.minimumTextHeight = 0.006
                let handler = VNImageRequestHandler(cgImage: cg, orientation: cgOrientation(image.imageOrientation), options: [:])
                try? handler.perform([req])
                let out: [Line] = (req.results ?? []).compactMap { o in
                    guard let c = o.topCandidates(1).first, !c.string.trimmingCharacters(in: .whitespaces).isEmpty else { return nil }
                    let b = o.boundingBox
                    return Line(t: c.string, x: Double(b.midX), y: Double(1 - b.midY), w: Double(b.width), h: Double(b.height))
                }
                cont.resume(returning: out)
            }
        }
    }

    static func cgOrientation(_ o: UIImage.Orientation) -> CGImagePropertyOrientation {
        switch o {
        case .up: return .up; case .down: return .down; case .left: return .left; case .right: return .right
        case .upMirrored: return .upMirrored; case .downMirrored: return .downMirrored
        case .leftMirrored: return .leftMirrored; case .rightMirrored: return .rightMirrored
        @unknown default: return .up
        }
    }

    static func payload(_ images: [UIImage]) async -> [[String: Any]] {
        var photos: [[String: Any]] = []
        for img in images {
            let lines = await read(img)
            let enc = lines.map { ["t": $0.t, "x": $0.x, "y": $0.y, "w": $0.w, "h": $0.h] as [String: Any] }
            photos.append(["lines": enc])
        }
        return photos
    }
}

struct WebScreen: UIViewRepresentable {
    let url: URL
    var onDone: () -> Void
    var onClose: () -> Void
    var onFail: () -> Void

    func makeCoordinator() -> Coordinator { Coordinator(self) }

    func makeUIView(context: Context) -> WKWebView {
        let cfg = WKWebViewConfiguration()
        cfg.userContentController.add(context.coordinator, name: "native")
        let wv = WKWebView(frame: .zero, configuration: cfg)
        wv.navigationDelegate = context.coordinator
        wv.isOpaque = false
        wv.backgroundColor = .clear
        wv.scrollView.contentInsetAdjustmentBehavior = .automatic
        context.coordinator.web = wv
        wv.load(URLRequest(url: url, cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: 15))
        return wv
    }
    func updateUIView(_ uiView: WKWebView, context: Context) {}

    final class Coordinator: NSObject, WKScriptMessageHandler, WKNavigationDelegate, VNDocumentCameraViewControllerDelegate, PHPickerViewControllerDelegate {
        var parent: WebScreen
        weak var web: WKWebView?
        var pendingId: Int?
        init(_ p: WebScreen) { parent = p }

        func reply(_ id: Int, _ obj: Any) {
            guard let d = try? JSONSerialization.data(withJSONObject: obj, options: [.fragmentsAllowed]), let s = String(data: d, encoding: .utf8) else { return }
            DispatchQueue.main.async { self.web?.evaluateJavaScript("window.__nativeReply && window.__nativeReply(\(id), \(s))", completionHandler: nil) }
        }

        func userContentController(_ ucc: WKUserContentController, didReceive message: WKScriptMessage) {
            guard let m = message.body as? [String: Any], let cmd = m["cmd"] as? String else { return }
            let id = m["id"] as? Int ?? 0
            switch cmd {
            case "info":
                reply(id, ["bridge": 1, "ocr": true, "camera": VNDocumentCameraViewController.isSupported,
                           "app": Bundle.main.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String ?? ""])
            case "ocr":
                pendingId = id
                present(source: (m["source"] as? String) ?? "camera")
            case "haptic":
                UIImpactFeedbackGenerator(style: .medium).impactOccurred(); reply(id, true)
            case "done": DispatchQueue.main.async { self.parent.onDone() }
            case "close": DispatchQueue.main.async { self.parent.onClose() }
            default: reply(id, ["error": "unknown_cmd"])
            }
        }

        private func top() -> UIViewController? {
            let scene = UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }.first
            var vc = scene?.windows.first(where: { $0.isKeyWindow })?.rootViewController
            while let p = vc?.presentedViewController { vc = p }
            return vc
        }
        private func present(source: String) {
            DispatchQueue.main.async {
                guard let host = self.top() else { if let id = self.pendingId { self.reply(id, ["error": "no_host"]) }; return }
                if source == "camera" && VNDocumentCameraViewController.isSupported {
                    let vc = VNDocumentCameraViewController(); vc.delegate = self; host.present(vc, animated: true)
                } else {
                    var c = PHPickerConfiguration(); c.filter = .images; c.selectionLimit = 4
                    let vc = PHPickerViewController(configuration: c); vc.delegate = self; host.present(vc, animated: true)
                }
            }
        }

        // Document camera: perspective-corrected, deskewed pages (what makes the table columns line up for the parser)
        func documentCameraViewController(_ controller: VNDocumentCameraViewController, didFinishWith scan: VNDocumentCameraScan) {
            let imgs = (0..<scan.pageCount).map { scan.imageOfPage(at: $0) }
            controller.dismiss(animated: true)
            finish(imgs)
        }
        func documentCameraViewControllerDidCancel(_ controller: VNDocumentCameraViewController) {
            controller.dismiss(animated: true); if let id = pendingId { reply(id, ["photos": []]) }
        }
        func documentCameraViewController(_ controller: VNDocumentCameraViewController, didFailWithError error: Error) {
            controller.dismiss(animated: true); if let id = pendingId { reply(id, ["error": "camera_failed"]) }
        }
        func picker(_ picker: PHPickerViewController, didFinishPicking results: [PHPickerResult]) {
            picker.dismiss(animated: true)
            guard !results.isEmpty else { if let id = pendingId { reply(id, ["photos": []]) }; return }
            var imgs: [UIImage] = []
            let g = DispatchGroup()
            for r in results where r.itemProvider.canLoadObject(ofClass: UIImage.self) {
                g.enter()
                r.itemProvider.loadObject(ofClass: UIImage.self) { o, _ in if let i = o as? UIImage { imgs.append(i) }; g.leave() }
            }
            g.notify(queue: .main) { self.finish(imgs) }
        }
        private func finish(_ imgs: [UIImage]) {
            guard let id = pendingId else { return }
            Task { let photos = await LabelOCR.payload(imgs); self.reply(id, ["photos": photos]) }
        }

        func webView(_ webView: WKWebView, didFail navigation: WKNavigation!, withError error: Error) { parent.onFail() }
        func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) { parent.onFail() }
        func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction, decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
            // only our own server may drive the bridge
            if let host = action.request.url?.host, host == URL(string: API.base)?.host { decisionHandler(.allow) }
            else if action.request.url?.scheme == "about" { decisionHandler(.allow) }
            else { decisionHandler(.cancel) }
        }
    }
}

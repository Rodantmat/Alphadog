import SwiftUI
import AVFoundation
import UIKit

// MARK: - Testable scanner logic (no AVFoundation here)

protocol CameraBackend: AnyObject {
    var isRunning: Bool { get }
    var torchIsOn: Bool { get }
    func startRunning()
    func stopRunning()
    func setTorch(_ on: Bool)
}

/// Rule: the flashlight is ALWAYS off and the session stopped when a code is decoded, the view disappears,
/// the app resigns active / backgrounds, or the scanner is deactivated.
final class ScanLogic {
    let backend: CameraBackend
    private(set) var delivered = false
    var onCode: ((String) -> Void)?

    init(backend: CameraBackend) { self.backend = backend }

    func start() { delivered = false; backend.startRunning() }

    func shutdown() {
        backend.setTorch(false)
        backend.stopRunning()
    }

    func decoded(_ code: String) {
        guard !delivered, backend.isRunning else { return }
        delivered = true
        shutdown()                  // torch off BEFORE the result opens
        onCode?(code)
    }
    func viewDisappeared() { shutdown() }
    func appBackgrounded() { shutdown() }
    func deactivate() { shutdown() }

    func setTorch(_ on: Bool) {
        if on && !backend.isRunning { return }
        backend.setTorch(on)
    }
}

enum ScannerStatus: Equatable {
    case running(hasTorch: Bool)
    case denied
    case noCamera
    case torchOff
}

final class AVBackend: CameraBackend {
    let session = AVCaptureSession()
    var device: AVCaptureDevice?
    private let queue = DispatchQueue(label: "alphadog.camera")
    var isRunning: Bool { session.isRunning }
    var torchIsOn: Bool { device?.torchMode == .on }

    func startRunning() { let s = session; queue.async { if !s.isRunning { s.startRunning() } } }
    func stopRunning() { let s = session; queue.async { if s.isRunning { s.stopRunning() } } }

    func setTorch(_ on: Bool) {
        guard let d = device, d.hasTorch else { return }
        do {
            try d.lockForConfiguration()
            if on { if d.isTorchModeSupported(.on) { d.torchMode = .on } } else { d.torchMode = .off }
            d.unlockForConfiguration()
        } catch {}
    }
}

// MARK: - UIKit controller

final class ScannerController: UIViewController, AVCaptureMetadataOutputObjectsDelegate {
    var onCode: ((String) -> Void)?
    var onStatus: ((ScannerStatus) -> Void)?

    private let backend = AVBackend()
    private lazy var logic = ScanLogic(backend: backend)
    private var preview: AVCaptureVideoPreviewLayer?
    private var configured = false
    private(set) var wantsRunning = false

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = .black
        logic.onCode = { [weak self] code in
            self?.wantsRunning = false
            self?.onStatus?(.torchOff)
            UINotificationFeedbackGenerator().notificationOccurred(.success)
            self?.onCode?(code)
        }
        NotificationCenter.default.addObserver(self, selector: #selector(appResigned), name: UIApplication.willResignActiveNotification, object: nil)
        NotificationCenter.default.addObserver(self, selector: #selector(appResigned), name: UIApplication.didEnterBackgroundNotification, object: nil)
    }

    override func viewDidLayoutSubviews() {
        super.viewDidLayoutSubviews()
        preview?.frame = view.bounds
    }

    override func viewWillDisappear(_ animated: Bool) {
        super.viewWillDisappear(animated)
        wantsRunning = false
        logic.viewDisappeared()
        onStatus?(.torchOff)
    }

    deinit {
        NotificationCenter.default.removeObserver(self)
        backend.setTorch(false)
        backend.session.stopRunning()
    }

    @objc private func appResigned() {
        wantsRunning = false
        logic.appBackgrounded()
        onStatus?(.torchOff)
    }

    func stopAndTorchOff() {
        wantsRunning = false
        logic.deactivate()
    }

    func setTorch(_ on: Bool) { logic.setTorch(on) }

    func start() {
        wantsRunning = true
        if AVCaptureDevice.default(for: .video) == nil { onStatus?(.noCamera); return }   // simulator: no camera, no permission prompt
        switch AVCaptureDevice.authorizationStatus(for: .video) {
        case .authorized: configureAndRun()
        case .notDetermined:
            AVCaptureDevice.requestAccess(for: .video) { [weak self] ok in
                DispatchQueue.main.async {
                    guard let self = self else { return }
                    if ok { if self.wantsRunning { self.configureAndRun() } } else { self.onStatus?(.denied) }
                }
            }
        default:
            onStatus?(.denied)
        }
    }

    private func configureAndRun() {
        if !configured {
            guard let dev = AVCaptureDevice.default(.builtInWideAngleCamera, for: .video, position: .back) ?? AVCaptureDevice.default(for: .video) else {
                onStatus?(.noCamera); return
            }
            backend.device = dev
            do {
                let input = try AVCaptureDeviceInput(device: dev)
                let session = backend.session
                session.beginConfiguration()
                if session.canAddInput(input) { session.addInput(input) }
                let out = AVCaptureMetadataOutput()
                if session.canAddOutput(out) {
                    session.addOutput(out)
                    out.setMetadataObjectsDelegate(self, queue: DispatchQueue.main)
                    let wanted: [AVMetadataObject.ObjectType] = [.ean13, .ean8, .upce]
                    out.metadataObjectTypes = wanted.filter { out.availableMetadataObjectTypes.contains($0) }
                }
                session.commitConfiguration()
                if dev.isFocusModeSupported(.continuousAutoFocus) {
                    try? dev.lockForConfiguration()
                    dev.focusMode = .continuousAutoFocus
                    dev.unlockForConfiguration()
                }
                let layer = AVCaptureVideoPreviewLayer(session: session)
                layer.videoGravity = .resizeAspectFill
                layer.frame = view.bounds
                view.layer.insertSublayer(layer, at: 0)
                preview = layer
                configured = true
            } catch {
                onStatus?(.noCamera); return
            }
        }
        onStatus?(.running(hasTorch: backend.device?.hasTorch ?? false))
        logic.start()
    }

    func metadataOutput(_ output: AVCaptureMetadataOutput, didOutput metadataObjects: [AVMetadataObject], from connection: AVCaptureConnection) {
        guard wantsRunning else { return }
        for obj in metadataObjects {
            guard let m = obj as? AVMetadataMachineReadableCodeObject, let code = m.stringValue, !code.isEmpty else { continue }
            logic.decoded(code)
            return
        }
    }
}

struct ScannerRepresentable: UIViewControllerRepresentable {
    let active: Bool
    let torchOn: Bool
    let onCode: (String) -> Void
    let onStatus: (ScannerStatus) -> Void

    func makeUIViewController(context: Context) -> ScannerController {
        let vc = ScannerController()
        vc.onCode = onCode
        vc.onStatus = onStatus
        return vc
    }

    func updateUIViewController(_ vc: ScannerController, context: Context) {
        vc.onCode = onCode
        vc.onStatus = onStatus
        if active {
            if !vc.wantsRunning { vc.start() }
            vc.setTorch(torchOn)
        } else {
            vc.stopAndTorchOff()
        }
    }

    static func dismantleUIViewController(_ vc: ScannerController, coordinator: ()) {
        vc.stopAndTorchOff()
    }
}

// MARK: - Scan tab

struct ScanView: View {
    @EnvironmentObject var store: AppStore
    @Environment(\.scenePhase) private var scenePhase
    @State private var torch = false
    @State private var hasTorch = false
    @State private var manual = false
    @State private var manualText = ""
    @State private var manualError: String?
    @State private var denied = false
    @State private var noCamera = false
    @State private var simulated = false

    private var active: Bool {
        store.tab == .scan && scenePhase == .active && store.sheet == nil && !manual && !denied && !noCamera
    }

    var body: some View {
        ZStack {
            Color.black.ignoresSafeArea()
            if denied || noCamera {
                deniedView
            } else {
                ScannerRepresentable(active: active, torchOn: torch, onCode: { code in
                    torch = false
                    handle(code)
                }, onStatus: { s in
                    switch s {
                    case .running(let t): hasTorch = t; denied = false; noCamera = false
                    case .denied: denied = true
                    case .noCamera: noCamera = true
                    case .torchOff: torch = false
                    }
                })
                .ignoresSafeArea()
                overlay
            }
        }
        .onChange(of: active) { on in if !on { torch = false } }
        .onChange(of: scenePhase) { _ in torch = false }
        .onDisappear { torch = false }
        .onAppear { runSimulatedScan() }
        .sheet(isPresented: $manual) { manualSheet }
    }

    /// `-simulateScan <EAN>` launch argument: feeds a decoded code through the same path as the camera (for simulator tests).
    private func runSimulatedScan() {
        guard !simulated, let ean = AppConfig.launchValue("-simulateScan") else { return }
        simulated = true
        Task {
            try? await Task.sleep(nanoseconds: 900_000_000)
            handle(ean)
        }
    }

    private var overlay: some View {
        VStack {
            Text(tr("scan.hint"))
                .font(.headline).foregroundColor(.white)
                .padding(.horizontal, 14).padding(.vertical, 8)
                .background(Color.black.opacity(0.55)).clipShape(Capsule())
                .padding(.top, 24)
            Spacer()
            RoundedRectangle(cornerRadius: 18, style: .continuous)
                .stroke(Color.white.opacity(0.9), lineWidth: 3)
                .frame(width: 280, height: 160)
                .accessibilityHidden(true)
            Spacer()
            HStack(spacing: 14) {
                if hasTorch {
                    Button { torch.toggle() } label: {
                        Label(torch ? tr("scan.torch_off") : tr("scan.torch_on"), systemImage: torch ? "flashlight.on.fill" : "flashlight.off.fill")
                            .font(.subheadline.weight(.semibold))
                            .padding(.horizontal, 16).frame(minHeight: 48)
                            .background(torch ? Theme.emerald : Color.black.opacity(0.6))
                            .foregroundColor(.white).clipShape(Capsule())
                    }
                }
                Button { torch = false; manual = true } label: {
                    Label(tr("scan.manual"), systemImage: "keyboard")
                        .font(.subheadline.weight(.semibold))
                        .padding(.horizontal, 16).frame(minHeight: 48)
                        .background(Color.black.opacity(0.6)).foregroundColor(.white).clipShape(Capsule())
                }
            }
            .padding(.bottom, 28)
        }
    }

    private var deniedView: some View {
        VStack(spacing: 14) {
            Image(systemName: "camera.fill").font(.largeTitle).foregroundColor(.white)
            Text(tr(denied ? "scan.err.denied_t" : "scan.err.nocam")).font(.headline).foregroundColor(.white).multilineTextAlignment(.center)
            if denied {
                Text(tr("scan.err.denied")).font(.subheadline).foregroundColor(.white.opacity(0.85)).multilineTextAlignment(.center)
                Button(tr("scan.enable")) {
                    if let u = URL(string: UIApplication.openSettingsURLString) { UIApplication.shared.open(u) }
                }.buttonStyle(PrimaryButtonStyle())
            }
            Button(tr("scan.manual")) { manual = true }.buttonStyle(QuietButtonStyle()).accessibilityIdentifier("scan.manual")
            Button(tr("scan.demo")) { handle(store.config.demoEans.first ?? "7702001082131") }
                .buttonStyle(PrimaryButtonStyle()).accessibilityIdentifier("scan.demo")
        }
        .padding(24)
    }

    private var manualSheet: some View {
        NavigationStack {
            Form {
                Section {
                    TextField(tr("scan.manual"), text: $manualText).keyboardType(.numberPad)
                    Text(tr("scan.manual_help")).font(.footnote).foregroundColor(.secondary)
                    if let e = manualError { Text(e).font(.footnote).foregroundColor(Theme.danger) }
                }
                Section {
                    Button(tr("scan.manual_go")) { submitManual() }
                    Button(tr("scan.demo")) { manual = false; handle(store.config.demoEans.first ?? "7702001082131") }
                }
            }
            .navigationTitle(tr("scan.manual"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar { ToolbarItem(placement: .cancellationAction) { Button(tr("common.close")) { manual = false } } }
        }
        .presentationDetents([.medium])
    }

    private func submitManual() {
        let d = manualText.filter { $0.isNumber }
        if ![8, 12, 13, 14].contains(d.count) { manualError = tr("scan.bad_len"); return }
        if !GTIN.isValid(d) { manualError = tr("scan.bad_check"); return }
        manualError = nil; manualText = ""; manual = false
        handle(d)
    }

    private func handle(_ code: String) {
        torch = false
        let d = code.filter { $0.isNumber }
        guard !d.isEmpty else { return }
        store.open(d, fromScan: true)
    }
}

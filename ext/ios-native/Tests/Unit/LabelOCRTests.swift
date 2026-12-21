import XCTest
import JavaScriptCore
@testable import AlphaDog

/// End to end on the CI simulator: render a Colombian-style two-column nutrition table as an image, read it with the app's real Vision OCR,
/// then run the SAME parser the server uses (ext/app/src/labelparse.js, executed in JavaScriptCore) on the OCR output.
final class LabelOCRTests: XCTestCase {
    func render(rows: [(String, String, String)], extra: [String] = []) -> UIImage {
        let size = CGSize(width: 1400, height: 1900)
        return UIGraphicsImageRenderer(size: size).image { ctx in
            UIColor.white.setFill(); ctx.fill(CGRect(origin: .zero, size: size))
            let f = UIFont.systemFont(ofSize: 46, weight: .regular), fb = UIFont.boldSystemFont(ofSize: 54)
            let a: [NSAttributedString.Key: Any] = [.font: f, .foregroundColor: UIColor.black]
            let ab: [NSAttributedString.Key: Any] = [.font: fb, .foregroundColor: UIColor.black]
            "INFORMACIÓN NUTRICIONAL".draw(at: CGPoint(x: 150, y: 80), withAttributes: ab)
            "Tamaño de porción: 1 unidad (30 g)".draw(at: CGPoint(x: 150, y: 170), withAttributes: a)
            "Por 100 g".draw(at: CGPoint(x: 760, y: 270), withAttributes: ab)
            "Por porción".draw(at: CGPoint(x: 1010, y: 270), withAttributes: ab)
            var y: CGFloat = 370
            for (l, v1, v2) in rows {
                l.draw(at: CGPoint(x: 150, y: y), withAttributes: a)
                v1.draw(at: CGPoint(x: 800, y: y), withAttributes: a)
                v2.draw(at: CGPoint(x: 1060, y: y), withAttributes: a)
                y += 95
            }
            y += 80
            for line in extra { line.draw(at: CGPoint(x: 150, y: y), withAttributes: a); y += 80 }
        }
    }

    func parserContext() throws -> JSContext {
        // #filePath = .../ext/ios-native/Tests/Unit/LabelOCRTests.swift -> .../ext/app/src/labelparse.js
        let url = URL(fileURLWithPath: #filePath).deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent()
            .appendingPathComponent("app/src/labelparse.js")
        var src = try String(contentsOf: url, encoding: .utf8)
        src = src.replacingOccurrences(of: "export function", with: "function").replacingOccurrences(of: "export const", with: "const")
        let ctx = try XCTUnwrap(JSContext())
        ctx.exceptionHandler = { _, e in XCTFail("JS error: \(e?.toString() ?? "?")") }
        ctx.evaluateScript(src)
        return ctx
    }

    func testVisionOutputFeedsTheServerParser() async throws {
        let rows = [("Calorías (kcal)", "480", "144"), ("Grasa total", "20 g", "6 g"), ("Grasa saturada", "9 g", "2.7 g"), ("Grasa trans", "0 g", "0 g"),
                    ("Carbohidratos totales", "64 g", "19.2 g"), ("Fibra dietaria", "2 g", "0.6 g"), ("Azúcares totales", "28 g", "8.4 g"),
                    ("Proteína", "6 g", "1.8 g"), ("Sodio", "400 mg", "120 mg")]
        let img = render(rows: rows, extra: ["INGREDIENTES: Harina de trigo, azúcar, grasa de palma, sal, polvo de hornear.", "CONTIENE: TRIGO."])
        let photos = await LabelOCR.payload([img])
        let lines = try XCTUnwrap(photos.first?["lines"] as? [[String: Any]])
        XCTAssertGreaterThan(lines.count, 15, "Vision read too little")
        for l in lines { XCTAssertTrue((0.0...1.0).contains(l["x"] as! Double) && (0.0...1.0).contains(l["y"] as! Double)) }

        let ctx = try parserContext()
        let json = String(data: try JSONSerialization.data(withJSONObject: photos), encoding: .utf8)!
        let out = ctx.evaluateScript("JSON.stringify(parseLabel(\(json)))")?.toString() ?? ""
        let r = try XCTUnwrap(try JSONSerialization.jsonObject(with: Data(out.utf8)) as? [String: Any])
        let nut = try XCTUnwrap(r["nutrition"] as? [String: Any], "no table parsed; issues: \(r["issues"] ?? "")  OCR: \(lines.map { $0["t"] as? String ?? "" })")
        let p100 = try XCTUnwrap(nut["per_100"] as? [String: Double])
        let expect: [String: Double] = ["energy_kcal": 480, "fat_g": 20, "saturated_fat_g": 9, "carbohydrates_g": 64, "sugars_g": 28, "protein_g": 6, "sodium_mg": 400]
        var wrong: [String] = []
        for (k, v) in expect where abs((p100[k] ?? -1) - v) > 0.2 { wrong.append("\(k) expected \(v) got \(p100[k].map { String($0) } ?? "nil")") }
        XCTAssertTrue(wrong.isEmpty, "wrong values: \(wrong); OCR: \(lines.map { $0["t"] as? String ?? "" })")
        XCTAssertNotNil(r["ingredients"] as? String)
    }
}

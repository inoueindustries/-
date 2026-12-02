import Foundation
import UIKit
import Vision
import Capacitor

/// 写真（base64）の 文字を iPhone の中で 読む。ネットには 送らない。
/// JS: Capacitor.registerPlugin('VisionOCR').recognize({ image: '<base64 jpeg/png>' }) → { lines: [{ text, confidence }] }
@objc(VisionOCRPlugin)
public class VisionOCRPlugin: CAPPlugin, CAPBridgedPlugin {
    public let identifier = "VisionOCRPlugin"
    public let jsName = "VisionOCR"
    public let pluginMethods: [CAPPluginMethod] = [
        CAPPluginMethod(name: "recognize", returnType: CAPPluginReturnPromise)
    ]

    @objc func recognize(_ call: CAPPluginCall) {
        guard var b64 = call.getString("image"), !b64.isEmpty else {
            call.reject("image がありません")
            return
        }
        if let comma = b64.firstIndex(of: ","), b64.hasPrefix("data:") {
            b64 = String(b64[b64.index(after: comma)...])
        }
        guard let data = Data(base64Encoded: b64, options: .ignoreUnknownCharacters),
              let image = UIImage(data: data),
              let cgImage = image.cgImage else {
            call.reject("画像を読めませんでした")
            return
        }
        let request = VNRecognizeTextRequest { request, error in
            if let error = error {
                call.reject("文字を読めませんでした: \(error.localizedDescription)")
                return
            }
            let observations = (request.results as? [VNRecognizedTextObservation]) ?? []
            var lines: [[String: Any]] = []
            for obs in observations {
                guard let top = obs.topCandidates(1).first else { continue }
                let box = obs.boundingBox
                lines.append([
                    "text": top.string,
                    "confidence": Double(top.confidence),
                    "x": Double(box.origin.x), "y": Double(1 - box.origin.y - box.size.height),
                    "w": Double(box.size.width), "h": Double(box.size.height)
                ])
            }
            call.resolve(["lines": lines])
        }
        request.recognitionLevel = .accurate
        request.usesLanguageCorrection = false
        request.recognitionLanguages = ["ja-JP", "en-US"]
        let orientation = CGImagePropertyOrientation(rawValue: UInt32(image.imageOrientation.exifValue)) ?? .up
        DispatchQueue.global(qos: .userInitiated).async {
            let handler = VNImageRequestHandler(cgImage: cgImage, orientation: orientation, options: [:])
            do {
                try handler.perform([request])
            } catch {
                call.reject("文字を読めませんでした: \(error.localizedDescription)")
            }
        }
    }
}

private extension UIImage.Orientation {
    var exifValue: Int {
        switch self {
        case .up: return 1
        case .down: return 3
        case .left: return 8
        case .right: return 6
        case .upMirrored: return 2
        case .downMirrored: return 4
        case .leftMirrored: return 5
        case .rightMirrored: return 7
        @unknown default: return 1
        }
    }
}

// One Vision pass over an oriented, numbered sequence. Coordinates use the top left origin.
import Foundation
import Vision
import CoreImage
import AppKit
import ImageIO

enum TrackError: Error {case usage, missingImage(String), noMask(String), writeFailed}
func run() throws {
    guard CommandLine.arguments.count == 3 else {throw TrackError.usage}
    let fm = FileManager.default
    let source = URL(fileURLWithPath: CommandLine.arguments[1],isDirectory: true)
    let target = URL(fileURLWithPath: CommandLine.arguments[2],isDirectory: true)
    try fm.createDirectory(at: target,withIntermediateDirectories: true)
    let files = try fm.contentsOfDirectory(at: source, includingPropertiesForKeys: nil)
        .filter{$0.pathExtension == "png"}.sorted{$0.path < $1.path}
    let request = VNGeneratePersonSegmentationRequest()
    request.qualityLevel = .accurate
    request.outputPixelFormat = kCVPixelFormatType_OneComponent8
    let context = CIContext()
    for f in files {
        try autoreleasepool {
            guard let data = CGImageSourceCreateWithURL(f as CFURL,nil),
                let image = CGImageSourceCreateImageAtIndex(data,0,nil) else {throw TrackError.missingImage(f.path)}
            let faceRequest = VNDetectFaceLandmarksRequest()
            try VNImageRequestHandler(cgImage:image,options:[:]).perform([request,faceRequest])
            guard let mask = request.results?.first?.pixelBuffer else {throw TrackError.noMask(f.path)}
            let ci = CIImage(cvPixelBuffer:mask)
            guard let cg = context.createCGImage(ci,from:ci.extent),
                let png = NSBitmapImageRep(cgImage:cg).representation(using:.png,properties:[:]) else {throw TrackError.writeFailed}
            let out = target.appendingPathComponent(f.lastPathComponent)
            var record = [String:Any]()
            if let face = faceRequest.results?.max(by:{$0.boundingBox.width<$1.boundingBox.width}),let lm = face.landmarks {
                let b = face.boundingBox
                func center(_ reg:VNFaceLandmarkRegion2D?) -> [Double] {
                    guard let r=reg,r.pointCount>0 else{return []}
                    let pts = r.normalizedPoints
                    let x = pts.map{Double($0.x)}.reduce(0,+)/Double(pts.count)
                    let y = pts.map{Double($0.y)}.reduce(0,+)/Double(pts.count)
                    return [b.minX+b.width*x,1-b.minY-b.height*y]
                }
                record = ["l":center(lm.leftEye),"r":center(lm.rightEye),"mouth":center(lm.outerLips),
                          "pos":[b.midX,1-b.midY,b.width,b.height]]
            }
            try png.write(to:out,options:.atomic)
            try JSONSerialization.data(withJSONObject:record).write(to:out.deletingPathExtension().appendingPathExtension("json"),options:.atomic)
        }
    }
}
do {try run()} catch {
    FileHandle.standardError.write(Data("Vision tracking failed \(error)\n".utf8))
    exit(1)
}

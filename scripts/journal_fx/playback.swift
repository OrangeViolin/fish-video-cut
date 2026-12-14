// Optional independent Mac decoder pass. No playback, uploads, or media changes.
import Foundation
import AVFoundation
import CoreMedia
import CoreVideo

enum CheckError: Error { case usage, video, reader, timing, decode }

func inspect() throws -> Int {
    guard CommandLine.arguments.count == 2 else { throw CheckError.usage }
    let asset = AVURLAsset(url: URL(fileURLWithPath: CommandLine.arguments[1]))
    guard let video = asset.tracks(withMediaType: .video).first else { throw CheckError.video }
    let reader = try AVAssetReader(asset: asset)
    let settings: [String:Any] = [
        kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_420YpCbCr10BiPlanarVideoRange
    ]
    let output = AVAssetReaderTrackOutput(track: video, outputSettings: settings)
    output.alwaysCopiesSampleData = false
    guard reader.canAdd(output) else { throw CheckError.reader }
    reader.add(output)
    guard reader.startReading() else { throw CheckError.reader }
    var n = 0
    var last = -1.0
    while let sample = output.copyNextSampleBuffer() {
        let pts = CMSampleBufferGetPresentationTimeStamp(sample).seconds
        guard pts > last else { throw CheckError.timing }
        n += 1
        last = pts
    }
    guard reader.status == .completed, reader.error == nil, n > 0 else { throw CheckError.decode }
    return n
}

do {
    print(try inspect())
} catch {
    FileHandle.standardError.write(Data("AVFoundation check failed. \(error)\n".utf8))
    exit(1)
}

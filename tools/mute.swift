// Copies only the video track of an MP4 (drops audio and metadata). Usage: mute <in.mp4> <out.mp4>
import AVFoundation
let a=CommandLine.arguments
let src=AVURLAsset(url:URL(fileURLWithPath:a[1]))
let comp=AVMutableComposition()
let vt=src.tracks(withMediaType:.video)[0]
let t=comp.addMutableTrack(withMediaType:.video,preferredTrackID:kCMPersistentTrackID_Invalid)!
try! t.insertTimeRange(CMTimeRange(start:.zero,duration:src.duration),of:vt,at:.zero)
t.preferredTransform=vt.preferredTransform
let out=URL(fileURLWithPath:a[2]); try? FileManager.default.removeItem(at:out)
let ex=AVAssetExportSession(asset:comp,presetName:AVAssetExportPresetPassthrough)!
ex.outputURL=out; ex.outputFileType = .mp4; ex.shouldOptimizeForNetworkUse=true
let s=DispatchSemaphore(value:0); ex.exportAsynchronously{s.signal()}; s.wait()
if ex.status != .completed { print("failed:",ex.error ?? "unknown"); exit(1) }

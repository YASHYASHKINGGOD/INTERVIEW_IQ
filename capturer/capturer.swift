// capturer.swift
// InterviewIQ — ScreenCaptureKit + Microphone audio capture helper
//
// Captures system audio (interviewer, via meeting app) and microphone (candidate)
// into a stereo 16-bit PCM WAV file at 16 kHz.
//   Left  channel = microphone  (candidate)
//   Right channel = system audio (interviewer)
//
// Usage:
//   ./capturer --output /tmp/interview_<session_id>.wav [--app "Google Chrome"]
//   Kill with SIGTERM or SIGINT to stop cleanly and flush the WAV file.
//
// Requires: macOS 13.0+, Screen Recording permission granted to the parent app.
// Build: see build.sh

import AVFoundation
import CoreMedia
import Foundation
import ScreenCaptureKit

// MARK: - Thread-safe audio storage

/// Accumulates Float32 PCM samples from two independent sources (mic + system audio).
/// All methods are safe to call from any thread.
final class AudioStorage: @unchecked Sendable {
    private let lock = NSLock()
    private var _mic = ContiguousArray<Float>()
    private var _sys = ContiguousArray<Float>()

    func appendMic(_ s: ContiguousArray<Float>) { lock.withLock { _mic.append(contentsOf: s) } }
    func appendSys(_ s: ContiguousArray<Float>) { lock.withLock { _sys.append(contentsOf: s) } }

    /// Returns a snapshot of both buffers (copy).
    func snapshot() -> (mic: ContiguousArray<Float>, sys: ContiguousArray<Float>) {
        lock.withLock { (_mic, _sys) }
    }
}

// MARK: - WAV writer

/// Writes a stereo 16-bit little-endian PCM WAV file.
func writeWAV(to path: String, mic: ContiguousArray<Float>, sys: ContiguousArray<Float>, sampleRate: UInt32) {
    let n = max(mic.count, sys.count)
    guard n > 0 else {
        fputs("[capturer] warning: nothing to write\n", stderr)
        return
    }

    // Clamp and convert Float32 → Int16
    @inline(__always) func f2i(_ f: Float) -> Int16 {
        Int16(max(-1.0, min(1.0, f)) * Float(Int16.max))
    }

    // Interleave: [mic_L, sys_R, mic_L, sys_R, ...]
    var stereo = ContiguousArray<Int16>(repeating: 0, count: n * 2)
    for i in 0..<n {
        stereo[i &* 2]     = f2i(i < mic.count ? mic[i] : 0)
        stereo[i &* 2 + 1] = f2i(i < sys.count ? sys[i] : 0)
    }

    // Build WAV header
    let numChannels: UInt16 = 2
    let bitsPerSample: UInt16 = 16
    let byteRate = sampleRate * UInt32(numChannels) * UInt32(bitsPerSample) / 8
    let blockAlign = numChannels * bitsPerSample / 8
    let dataSize = UInt32(stereo.count) * UInt32(MemoryLayout<Int16>.size)

    var header = Data()
    func str(_ s: String) { header.append(contentsOf: s.utf8) }
    func u16(_ v: UInt16) { withUnsafeBytes(of: v.littleEndian) { header.append(contentsOf: $0) } }
    func u32(_ v: UInt32) { withUnsafeBytes(of: v.littleEndian) { header.append(contentsOf: $0) } }

    str("RIFF"); u32(36 + dataSize); str("WAVE")
    str("fmt "); u32(16); u16(1 /*PCM*/); u16(numChannels)
    u32(sampleRate); u32(byteRate); u16(blockAlign); u16(bitsPerSample)
    str("data"); u32(dataSize)

    // Append PCM bytes
    stereo.withUnsafeBufferPointer { buf in
        let raw = UnsafeRawBufferPointer(start: buf.baseAddress!, count: buf.count * MemoryLayout<Int16>.size)
        header.append(contentsOf: raw)
    }

    let url = URL(fileURLWithPath: path)
    do {
        try header.write(to: url, options: .atomic)
        let durationSec = Double(n) / Double(sampleRate)
        fputs(String(format: "[capturer] wrote %.1fs of audio (%d bytes) → %@\n",
                     durationSec, header.count, path), stderr)
    } catch {
        fputs("[capturer] write error: \(error)\n", stderr)
    }
}

// MARK: - Capturer

@available(macOS 13.0, *)
final class Capturer: NSObject {
    let outputPath: String
    let appName: String?

    static let targetSampleRate: Double = 16_000

    let storage = AudioStorage()
    let engine = AVAudioEngine()
    var stream: SCStream?
    // Simple Bool flag — written on main thread, read on audio threads.
    // Worst case: a few extra buffers processed after stop. Acceptable for MVP.
    var isRunning = false

    init(outputPath: String, appName: String?) {
        self.outputPath = outputPath
        self.appName = appName
    }

    // MARK: Start

    func start() async throws {
        isRunning = true
        try setupMic()
        do {
            try await setupSystemAudio()
        } catch {
            // System audio is best-effort. If ScreenCaptureKit is denied (terminal,
            // macOS < 13, permission not granted yet), capture mic only.
            fputs("[capturer] system audio unavailable (\(error.localizedDescription)) — mic only\n", stderr)
        }
        fputs("[capturer] recording — send SIGTERM to stop\n", stderr)
    }

    // MARK: Stop

    func stop() {
        guard isRunning else { return }
        isRunning = false
        engine.stop()
        stream?.stopCapture()
        let (mic, sys) = storage.snapshot()
        writeWAV(to: outputPath, mic: mic, sys: sys, sampleRate: UInt32(Self.targetSampleRate))
    }

    // MARK: - Microphone capture (AVAudioEngine)

    private func setupMic() throws {
        let inputNode = engine.inputNode
        let inputFormat = inputNode.outputFormat(forBus: 0)

        let targetFormat = AVAudioFormat(
            commonFormat: .pcmFormatFloat32,
            sampleRate: Self.targetSampleRate,
            channels: 1,
            interleaved: false
        )!

        guard let converter = AVAudioConverter(from: inputFormat, to: targetFormat) else {
            throw NSError(domain: "capturer", code: 1,
                          userInfo: [NSLocalizedDescriptionKey: "Cannot create mic audio converter"])
        }

        inputNode.installTap(onBus: 0, bufferSize: 4096, format: inputFormat) { [weak self] buf, _ in
            guard let self, self.isRunning else { return }

            let outCapacity = AVAudioFrameCount(
                Double(buf.frameLength) * Self.targetSampleRate / inputFormat.sampleRate
            ) + 64

            guard let out = AVAudioPCMBuffer(pcmFormat: targetFormat, frameCapacity: outCapacity) else { return }

            var inputConsumed = false
            var convError: NSError?
            _ = converter.convert(to: out, error: &convError) { _, status in
                guard !inputConsumed else { status.pointee = .noDataNow; return nil }
                status.pointee = .haveData
                inputConsumed = true
                return buf
            }
            if let e = convError {
                fputs("[capturer] mic conversion error: \(e.localizedDescription)\n", stderr)
                return
            }

            let n = Int(out.frameLength)
            guard n > 0, let ptr = out.floatChannelData?[0] else { return }
            let samples = ContiguousArray(UnsafeBufferPointer(start: ptr, count: n))
            self.storage.appendMic(samples)
        }

        engine.prepare()
        try engine.start()
        fputs("[capturer] mic started at \(Int(inputFormat.sampleRate)) Hz → resampled to \(Int(Self.targetSampleRate)) Hz\n", stderr)
    }

    // MARK: - System audio capture (ScreenCaptureKit)

    private func setupSystemAudio() async throws {
        let content: SCShareableContent
        do {
            content = try await SCShareableContent.current
        } catch {
            // Likely permission denied
            throw NSError(domain: "capturer", code: 2,
                          userInfo: [NSLocalizedDescriptionKey:
                            "ScreenCaptureKit permission denied. Grant Screen Recording to the app in System Settings → Privacy & Security → Screen Recording. Error: \(error)"])
        }

        guard let display = content.displays.first else {
            throw NSError(domain: "capturer", code: 3,
                          userInfo: [NSLocalizedDescriptionKey: "No display found"])
        }

        // Build content filter — target a specific app or capture all display audio
        let filter: SCContentFilter
        if let appQuery = appName, !appQuery.isEmpty {
            let matches = content.applications.filter {
                $0.applicationName.lowercased().contains(appQuery.lowercased())
            }
            if !matches.isEmpty {
                filter = SCContentFilter(display: display, including: matches, exceptingWindows: [])
                let names = matches.map { $0.applicationName }.joined(separator: ", ")
                fputs("[capturer] system audio source: \(names)\n", stderr)
            } else {
                fputs("[capturer] '\(appQuery)' not found — capturing all display audio instead\n", stderr)
                filter = SCContentFilter(display: display, excludingWindows: [])
            }
        } else {
            fputs("[capturer] system audio source: all display audio\n", stderr)
            filter = SCContentFilter(display: display, excludingWindows: [])
        }

        let config = SCStreamConfiguration()
        config.capturesAudio = true
        config.sampleRate = Int(Self.targetSampleRate)
        config.channelCount = 1
        config.excludesCurrentProcessAudio = true
        // Minimal video config to reduce CPU/GPU overhead (we only need audio)
        config.width = 2
        config.height = 2
        config.minimumFrameInterval = CMTime(value: 1, timescale: 1)  // 1 fps

        let s = SCStream(filter: filter, configuration: config, delegate: nil)
        try s.addStreamOutput(self, type: .audio, sampleHandlerQueue: .global(qos: .userInteractive))
        try await s.startCapture()
        self.stream = s
        fputs("[capturer] system audio capture started at \(Int(Self.targetSampleRate)) Hz mono\n", stderr)
    }
}

// MARK: - SCStreamOutput

@available(macOS 13.0, *)
extension Capturer: SCStreamOutput {
    func stream(_ stream: SCStream, didOutputSampleBuffer sampleBuffer: CMSampleBuffer, of type: SCStreamOutputType) {
        guard type == .audio, isRunning else { return }

        guard let blockBuffer = CMSampleBufferGetDataBuffer(sampleBuffer),
              CMSampleBufferGetNumSamples(sampleBuffer) > 0 else { return }

        var dataPtr: UnsafeMutablePointer<CChar>?
        var dataLen = 0
        guard CMBlockBufferGetDataPointer(
            blockBuffer, atOffset: 0,
            lengthAtOffsetOut: nil, totalLengthOut: &dataLen,
            dataPointerOut: &dataPtr
        ) == kCMBlockBufferNoErr, let ptr = dataPtr else { return }

        let floatCount = dataLen / MemoryLayout<Float>.size
        guard floatCount > 0 else { return }

        // ScreenCaptureKit delivers Float32 PCM at the configured sample rate
        let samples = ptr.withMemoryRebound(to: Float.self, capacity: floatCount) {
            ContiguousArray(UnsafeBufferPointer(start: $0, count: floatCount))
        }
        storage.appendSys(samples)
    }
}

// MARK: - Entry point

guard #available(macOS 13.0, *) else {
    fputs("[capturer] error: macOS 13.0 or later is required\n", stderr)
    exit(1)
}

// Parse CLI arguments
var outputPath = "/tmp/interviewiq_capture.wav"
var appName: String? = nil

let argv = Array(CommandLine.arguments.dropFirst())
var argIdx = 0
while argIdx < argv.count {
    switch argv[argIdx] {
    case "--output", "-o":
        argIdx += 1; if argIdx < argv.count { outputPath = argv[argIdx] }
    case "--app", "-a":
        argIdx += 1; if argIdx < argv.count { appName = argv[argIdx] }
    default:
        break
    }
    argIdx += 1
}

fputs("[capturer] output: \(outputPath)\n", stderr)

let capturer = Capturer(outputPath: outputPath, appName: appName)

// Use DispatchSource for signal handling (works with RunLoop.main)
signal(SIGTERM, SIG_IGN)
signal(SIGINT, SIG_IGN)

let sigtermSrc = DispatchSource.makeSignalSource(signal: SIGTERM, queue: .main)
sigtermSrc.setEventHandler { capturer.stop(); exit(0) }
sigtermSrc.resume()

let sigintSrc = DispatchSource.makeSignalSource(signal: SIGINT, queue: .main)
sigintSrc.setEventHandler { capturer.stop(); exit(0) }
sigintSrc.resume()

Task {
    do {
        try await capturer.start()
    } catch {
        fputs("[capturer] start failed: \(error.localizedDescription)\n", stderr)
        exit(1)
    }
}

RunLoop.main.run()

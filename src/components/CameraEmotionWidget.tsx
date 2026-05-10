import { useEffect, useRef, useState } from "react";
import { Camera, CameraOff, Loader2 } from "lucide-react";
import * as faceapi from "face-api.js";
import { FaceLandmarker, FilesetResolver } from "@mediapipe/tasks-vision";
import { cn } from "../utils";

type EmotionKey = "neutral" | "happy" | "sad" | "angry" | "fearful" | "disgusted" | "surprised";

interface EmotionResult {
  key: EmotionKey;
  label: string;
  score: number;
}

interface ExpressionSignal {
  label: string;
  value: number;
}

interface ExpressionSummary {
  headline: string;
  signals: ExpressionSignal[];
}

const FACE_API_MODEL_URL = "/models";
const MEDIAPIPE_WASM_URL = "/mediapipe/wasm";
const MEDIAPIPE_MODEL_URL = "/models/face_landmarker.task";

const EMOTION_LABELS: Record<EmotionKey, string> = {
  neutral: "平静",
  happy: "愉快",
  sad: "低落",
  angry: "烦躁",
  fearful: "紧张",
  disgusted: "抵触",
  surprised: "惊讶",
};

const EMOTION_COLORS: Record<EmotionKey, string> = {
  neutral: "bg-sky-400",
  happy: "bg-emerald-400",
  sad: "bg-indigo-400",
  angry: "bg-rose-400",
  fearful: "bg-amber-400",
  disgusted: "bg-lime-500",
  surprised: "bg-fuchsia-400",
};

let faceApiModelsPromise: Promise<void> | null = null;
let landmarkerPromise: Promise<FaceLandmarker> | null = null;

function loadFaceApiModels() {
  if (!faceApiModelsPromise) {
    faceApiModelsPromise = Promise.all([
      faceapi.nets.tinyFaceDetector.loadFromUri(FACE_API_MODEL_URL),
      faceapi.nets.faceExpressionNet.loadFromUri(FACE_API_MODEL_URL),
    ]).then(() => undefined);
  }
  return faceApiModelsPromise;
}

function loadFaceLandmarker() {
  if (!landmarkerPromise) {
    landmarkerPromise = FilesetResolver.forVisionTasks(MEDIAPIPE_WASM_URL).then((vision) =>
      FaceLandmarker.createFromOptions(vision, {
        baseOptions: {
          modelAssetPath: MEDIAPIPE_MODEL_URL,
          delegate: "GPU",
        },
        runningMode: "VIDEO",
        numFaces: 1,
        outputFaceBlendshapes: true,
      }),
    );
  }
  return landmarkerPromise;
}

function pickEmotion(expressions: faceapi.FaceExpressions): EmotionResult {
  const entries = Object.entries(expressions as unknown as Record<EmotionKey, number>) as Array<[EmotionKey, number]>;
  const [key, score] = entries.reduce(
    (best, current) => (current[1] > best[1] ? current : best),
    ["neutral", 0] as [EmotionKey, number],
  );
  return {
    key,
    label: EMOTION_LABELS[key],
    score,
  };
}

function scoreOf(scores: Map<string, number>, names: string[]) {
  if (names.length === 0) {
    return 0;
  }
  return names.reduce((sum, name) => sum + (scores.get(name) ?? 0), 0) / names.length;
}

function describeLevel(value: number) {
  if (value >= 0.55) {
    return "较明显";
  }
  if (value >= 0.28) {
    return "有一点";
  }
  return "较轻";
}

function summarizeBlendshapes(categories: Array<{ categoryName: string; score: number }>): ExpressionSummary {
  const scores = new Map(categories.map((item) => [item.categoryName, item.score]));
  const smile = scoreOf(scores, ["mouthSmileLeft", "mouthSmileRight"]);
  const browTension = scoreOf(scores, ["browDownLeft", "browDownRight"]);
  const eyeOpenness = scoreOf(scores, ["eyeWideLeft", "eyeWideRight"]);
  const eyeNarrowing = scoreOf(scores, ["eyeSquintLeft", "eyeSquintRight"]);
  const mouthPress = scoreOf(scores, ["mouthPressLeft", "mouthPressRight"]);
  const jawOpen = scores.get("jawOpen") ?? 0;

  const signals = [
    { label: `嘴角上扬 ${describeLevel(smile)}`, value: smile },
    { label: `眉眼紧张 ${describeLevel(Math.max(browTension, mouthPress))}`, value: Math.max(browTension, mouthPress) },
    { label: `眼睛睁大 ${describeLevel(eyeOpenness)}`, value: eyeOpenness },
    { label: `眼部收紧 ${describeLevel(eyeNarrowing)}`, value: eyeNarrowing },
    { label: `张口幅度 ${describeLevel(jawOpen)}`, value: jawOpen },
  ].sort((left, right) => right.value - left.value);

  const active = signals.filter((item) => item.value >= 0.18).slice(0, 2);
  const headline =
    active.length > 0
      ? active.map((item) => item.label).join("，")
      : "当前面部动作比较平稳，没有明显突出的表情系数";

  return {
    headline,
    signals: signals.slice(0, 3),
  };
}

export function CameraEmotionWidget() {
  const videoRef = useRef<HTMLVideoElement>(null);
  const intervalRef = useRef<number | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const landmarkerRef = useRef<FaceLandmarker | null>(null);
  const [isActive, setIsActive] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [status, setStatus] = useState("点击开启摄像头");
  const [emotion, setEmotion] = useState<EmotionResult | null>(null);
  const [summary, setSummary] = useState<ExpressionSummary | null>(null);
  const [history, setHistory] = useState<EmotionResult[]>([]);

  const stopCamera = () => {
    if (intervalRef.current) {
      window.clearInterval(intervalRef.current);
      intervalRef.current = null;
    }
    streamRef.current?.getTracks().forEach((track) => track.stop());
    streamRef.current = null;
    if (videoRef.current) {
      videoRef.current.srcObject = null;
    }
    setIsActive(false);
    setStatus("点击开启摄像头");
  };

  const runDetection = async () => {
    const video = videoRef.current;
    const landmarker = landmarkerRef.current;
    if (!video || !landmarker || video.readyState < 2) {
      return;
    }

    const faceDetection = await faceapi
      .detectSingleFace(
        video,
        new faceapi.TinyFaceDetectorOptions({
          inputSize: 224,
          scoreThreshold: 0.45,
        }),
      )
      .withFaceExpressions();

    const landmarkResult = landmarker.detectForVideo(video, performance.now());
    const categories = landmarkResult.faceBlendshapes?.[0]?.categories ?? [];

    if (!faceDetection && categories.length === 0) {
      setStatus("未检测到人脸");
      return;
    }

    if (faceDetection) {
      const nextEmotion = pickEmotion(faceDetection.expressions);
      setEmotion(nextEmotion);
      setHistory((prev) => [nextEmotion, ...prev].slice(0, 8));
    }
    if (categories.length > 0) {
      setSummary(summarizeBlendshapes(categories));
    }
    setStatus("识别中");
  };

  const startCamera = async () => {
    setIsLoading(true);
    setStatus("正在加载模型");
    try {
      const [, landmarker] = await Promise.all([loadFaceApiModels(), loadFaceLandmarker()]);
      landmarkerRef.current = landmarker;
      setStatus("正在打开摄像头");
      const stream = await navigator.mediaDevices.getUserMedia({
        video: {
          facingMode: "user",
          width: { ideal: 360 },
          height: { ideal: 270 },
        },
        audio: false,
      });
      streamRef.current = stream;
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        await videoRef.current.play();
      }
      setIsActive(true);
      setStatus("识别中");
      await runDetection();
      intervalRef.current = window.setInterval(() => {
        void runDetection();
      }, 1200);
    } catch (error) {
      console.error("Camera emotion widget failed", error);
      stopCamera();
      const message = error instanceof Error ? error.message.toLowerCase() : "";
      if (message.includes("model") || message.includes("404")) {
        setStatus("模型文件不可用");
      } else if (message.includes("permission") || message.includes("notallowed")) {
        setStatus("摄像头权限未开启");
      } else {
        setStatus("摄像头或模型不可用");
      }
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => stopCamera, []);

  const confidence = emotion ? Math.round(emotion.score * 100) : 0;

  return (
    <div className="absolute right-4 top-24 z-20 w-56 overflow-hidden rounded-[8px] border border-white/50 bg-white/45 text-slate-800 shadow-xl backdrop-blur-xl">
      <div className="relative aspect-video bg-slate-900">
        <video
          ref={videoRef}
          className={cn("h-full w-full object-cover", !isActive && "opacity-30")}
          muted
          playsInline
        />
        {!isActive && (
          <div className="absolute inset-0 flex items-center justify-center text-white/80">
            {isLoading ? <Loader2 className="h-7 w-7 animate-spin" /> : <Camera className="h-7 w-7" />}
          </div>
        )}
        {isActive && emotion && (
          <div className="absolute left-2 top-2 rounded-full bg-black/45 px-2 py-0.5 text-xs font-semibold text-white backdrop-blur">
            {emotion.label}
          </div>
        )}
      </div>

      <div className="space-y-3 p-3">
        <div className="flex items-center justify-between gap-2">
          <div>
            <div className="text-xs font-semibold text-slate-500">情绪标签</div>
            <div className="text-sm font-bold text-slate-900">{emotion?.label ?? "待识别"}</div>
          </div>
          <button
            onClick={isActive ? stopCamera : startCamera}
            disabled={isLoading}
            className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-[#D97757] text-white shadow-sm transition-colors hover:bg-[#C26344] disabled:cursor-wait disabled:opacity-70"
            aria-label={isActive ? "关闭摄像头" : "开启摄像头"}
            title={isActive ? "关闭摄像头" : "开启摄像头"}
          >
            {isActive ? <CameraOff className="h-4 w-4" /> : <Camera className="h-4 w-4" />}
          </button>
        </div>

        <div>
          <div className="mb-1 flex justify-between text-xs text-slate-500">
            <span>{status}</span>
            <span>{confidence}%</span>
          </div>
          <div className="h-1.5 overflow-hidden rounded-full bg-white/70">
            <div
              className={cn("h-full rounded-full transition-all", emotion ? EMOTION_COLORS[emotion.key] : "bg-slate-300")}
              style={{ width: `${confidence}%` }}
            />
          </div>
        </div>

        <div className="rounded-[8px] bg-white/55 p-2">
          <div className="mb-1 text-xs font-semibold text-slate-500">表情系数归纳</div>
          <div className="text-xs leading-5 text-slate-700">{summary?.headline ?? "开启后显示面部动作线索"}</div>
          {summary && (
            <div className="mt-2 space-y-1">
              {summary.signals.map((item) => (
                <div key={item.label} className="flex items-center gap-2">
                  <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-white/80">
                    <div className="h-full rounded-full bg-slate-500/70" style={{ width: `${Math.round(item.value * 100)}%` }} />
                  </div>
                  <span className="w-8 text-right text-[11px] text-slate-500">{Math.round(item.value * 100)}%</span>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="flex h-5 items-end gap-1">
          {history.length === 0 ? (
            <div className="text-xs text-slate-400">趋势将在识别后显示</div>
          ) : (
            history.map((item, index) => (
              <div
                key={`${item.key}-${index}`}
                className={cn("w-3 rounded-full", EMOTION_COLORS[item.key])}
                style={{ height: `${Math.max(20, Math.round(item.score * 100))}%` }}
                title={`${item.label} ${Math.round(item.score * 100)}%`}
              />
            ))
          )}
        </div>
      </div>
    </div>
  );
}

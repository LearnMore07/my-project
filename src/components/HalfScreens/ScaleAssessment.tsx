import { useMemo, useState } from "react";
import { ArrowLeft, CheckCircle2, ClipboardList, X } from "lucide-react";
import { cn } from "../../utils";

type ScaleType =
  | "depression_state"
  | "anxiety_level"
  | "sleep_quality"
  | "stress_perception"
  | "study_burnout"
  | "wellbeing"
  | "resilience"
  | "self_esteem"
  | "social_anxiety"
  | "emotion_regulation"
  | "social_battery"
  | "procrastination_type"
  | "learning_motivation"
  | "emotion_expression"
  | "conflict_style"
  | "emotion_recovery"
  | "schedule_persona"
  | "decision_style"
  | "focus_style"
  | "animal_personality";

type ScaleCategory = "professional" | "fun";
type Stage = "catalog" | "questionnaire" | "result";

interface ScaleOption {
  label: string;
  score: number;
}

interface ScaleQuestion {
  id: string;
  text: string;
}

interface ScaleBand {
  min: number;
  max: number;
  level: string;
  recommendation: string;
}

interface ScaleDefinition {
  type: ScaleType;
  name: string;
  shortName: string;
  category: ScaleCategory;
  description: string;
  estimatedMinutes: number;
  options: ScaleOption[];
  questions: ScaleQuestion[];
  bands: ScaleBand[];
  reverseScore?: boolean;
  reverseQuestionIndexes?: number[];
}

export interface ScaleAssessmentResult {
  scaleType: ScaleType;
  scaleName: string;
  category: ScaleCategory;
  categoryLabel: string;
  score: number;
  level: string;
  recommendation: string;
  summary: string;
}

interface ScaleAssessmentProps {
  onClose: () => void;
  initialScaleIntent?: string;
  onComplete?: (result: ScaleAssessmentResult) => void;
}

const UNIFIED_OPTIONS: ScaleOption[] = [
  { label: "从不", score: 0 },
  { label: "很少", score: 1 },
  { label: "有时", score: 2 },
  { label: "经常", score: 3 },
  { label: "几乎总是", score: 4 },
];

const DEFAULT_RISK_BANDS: ScaleBand[] = [
  { min: 0, max: 6, level: "正常", recommendation: "当前整体状态在可控范围，建议继续保持规律作息与日常运动。" },
  { min: 7, max: 12, level: "轻度", recommendation: "建议先做一周自我调节训练，并观察状态变化趋势。" },
  { min: 13, max: 18, level: "中度", recommendation: "建议尽快联系心理老师或可信赖同伴，建立更稳定支持。" },
  { min: 19, max: 24, level: "高风险", recommendation: "建议优先寻求专业心理支持，如出现危机信号请立即求助。" },
];

const SCALE_DEFINITIONS: Record<ScaleType, ScaleDefinition> = {
  depression_state: {
    type: "depression_state",
    name: "抑郁状态评估",
    shortName: "抑郁状态",
    category: "professional",
    description: "用于识别近期情绪低落与动力下降状态。",
    estimatedMinutes: 2,
    options: UNIFIED_OPTIONS,
    questions: [
      { id: "depression-1", text: "我很难从以前喜欢的事情中获得快乐" },
      { id: "depression-2", text: "我经常感到情绪低落" },
      { id: "depression-3", text: "我觉得做事情缺乏动力" },
      { id: "depression-4", text: "我对未来缺乏期待" },
      { id: "depression-5", text: "我感觉自己价值不高" },
      { id: "depression-6", text: "我经常觉得疲惫或无精打采" },
    ],
    bands: DEFAULT_RISK_BANDS,
  },
  anxiety_level: {
    type: "anxiety_level",
    name: "焦虑水平评估",
    shortName: "焦虑水平",
    category: "professional",
    description: "评估紧张、担忧和无法放松的强度。",
    estimatedMinutes: 2,
    options: UNIFIED_OPTIONS,
    questions: [
      { id: "anxiety-1", text: "我经常感到紧张或不安" },
      { id: "anxiety-2", text: "我很难停止担忧" },
      { id: "anxiety-3", text: "我容易对事情过度担心" },
      { id: "anxiety-4", text: "我感到难以放松" },
      { id: "anxiety-5", text: "我经常感到烦躁" },
      { id: "anxiety-6", text: "我担心未来可能发生的不好的事情" },
    ],
    bands: DEFAULT_RISK_BANDS,
  },
  sleep_quality: {
    type: "sleep_quality",
    name: "睡眠质量评估",
    shortName: "睡眠质量",
    category: "professional",
    description: "识别入睡、维持睡眠及日间状态受损情况。",
    estimatedMinutes: 2,
    options: UNIFIED_OPTIONS,
    questions: [
      { id: "sleep-1", text: "我入睡需要很长时间" },
      { id: "sleep-2", text: "我夜间容易醒来" },
      { id: "sleep-3", text: "我醒来后难以再次入睡" },
      { id: "sleep-4", text: "我觉得睡眠不够恢复精力" },
      { id: "sleep-5", text: "睡眠问题影响我的学习或工作" },
      { id: "sleep-6", text: "我对白天的精神状态不满意" },
    ],
    bands: [
      { min: 0, max: 6, level: "睡眠状态良好", recommendation: "继续保持当前作息节律，减少睡前信息刺激。" },
      { min: 7, max: 12, level: "轻度睡眠困扰", recommendation: "建议固定睡前流程并连续跟踪 1-2 周。" },
      { min: 13, max: 18, level: "中度睡眠困扰", recommendation: "建议结合减压训练，并评估学习/生活节奏负荷。" },
      { min: 19, max: 24, level: "重度睡眠困扰", recommendation: "建议尽快寻求专业支持，优先修复睡眠系统。" },
    ],
  },
  stress_perception: {
    type: "stress_perception",
    name: "压力感知量表",
    shortName: "压力感知",
    category: "professional",
    description: "衡量近期压力主观感受与失控感。",
    estimatedMinutes: 2,
    options: UNIFIED_OPTIONS,
    questions: [
      { id: "stress-1", text: "最近我觉得生活难以掌控" },
      { id: "stress-2", text: "我觉得任务和压力很多" },
      { id: "stress-3", text: "我常觉得时间不够用" },
      { id: "stress-4", text: "我觉得事情经常超出我的能力" },
      { id: "stress-5", text: "我难以放松" },
      { id: "stress-6", text: "我常觉得被压力包围" },
    ],
    bands: [
      { min: 0, max: 6, level: "压力可控", recommendation: "目前压力在可管理范围，可保持当前节奏。" },
      { min: 7, max: 12, level: "轻度压力", recommendation: "建议每天安排固定减压时间，避免累积透支。" },
      { min: 13, max: 18, level: "中度压力", recommendation: "建议优先级重排并减少非必要任务，稳定恢复节奏。" },
      { min: 19, max: 24, level: "高压力", recommendation: "建议尽快寻求支持系统，必要时联系专业心理资源。" },
    ],
  },
  study_burnout: {
    type: "study_burnout",
    name: "学习倦怠量表",
    shortName: "学习倦怠",
    category: "professional",
    description: "评估学习疲惫、动力衰减和意义感下降。",
    estimatedMinutes: 2,
    options: UNIFIED_OPTIONS,
    questions: [
      { id: "burnout-1", text: "学习让我感到疲惫" },
      { id: "burnout-2", text: "我对课程逐渐失去兴趣" },
      { id: "burnout-3", text: "我觉得学习没有意义" },
      { id: "burnout-4", text: "我学习时经常提不起精神" },
      { id: "burnout-5", text: "我很难保持学习动力" },
      { id: "burnout-6", text: "我对作业和考试感到厌倦" },
    ],
    bands: [
      { min: 0, max: 6, level: "倦怠较低", recommendation: "状态整体稳定，建议保持规律学习与休息交替。" },
      { min: 7, max: 12, level: "轻度倦怠", recommendation: "建议减少并行任务，增加阶段性成就反馈。" },
      { min: 13, max: 18, level: "中度倦怠", recommendation: "建议短期降载并优先恢复精力，再逐步回升目标。" },
      { min: 19, max: 24, level: "高倦怠", recommendation: "建议尽快联系导师/心理支持，防止长期透支。" },
    ],
  },
  wellbeing: {
    type: "wellbeing",
    name: "心理幸福感",
    shortName: "幸福感",
    category: "professional",
    description: "用于评估积极体验与生活意义感水平。",
    estimatedMinutes: 2,
    options: UNIFIED_OPTIONS,
    reverseScore: true,
    questions: [
      { id: "wellbeing-1", text: "最近我整体心情很好" },
      { id: "wellbeing-2", text: "我经常感到快乐" },
      { id: "wellbeing-3", text: "我对生活感到满意" },
      { id: "wellbeing-4", text: "我对未来持乐观态度" },
      { id: "wellbeing-5", text: "我觉得生活有意义" },
      { id: "wellbeing-6", text: "我觉得每天都有值得期待的事情" },
    ],
    bands: [
      { min: 0, max: 6, level: "幸福感良好", recommendation: "积极资源较充足，建议继续维持有意义活动。" },
      { min: 7, max: 12, level: "幸福感轻度下降", recommendation: "建议增加高恢复活动，并记录每日小成就。" },
      { min: 13, max: 18, level: "幸福感中度下降", recommendation: "建议调整目标负荷并主动连接支持关系。" },
      { min: 19, max: 24, level: "幸福感明显下降", recommendation: "建议尽快寻求专业支持，避免持续性低落。" },
    ],
  },
  resilience: {
    type: "resilience",
    name: "心理韧性",
    shortName: "心理韧性",
    category: "professional",
    description: "评估面对压力与挫折时的恢复能力。",
    estimatedMinutes: 2,
    options: UNIFIED_OPTIONS,
    questions: [
      { id: "resilience-1", text: "遇到困难我能迅速调整状态" },
      { id: "resilience-2", text: "我相信自己可以克服挑战" },
      { id: "resilience-3", text: "压力大的时候我仍能坚持" },
      { id: "resilience-4", text: "我能从失败中恢复" },
      { id: "resilience-5", text: "挫折让我成长" },
      { id: "resilience-6", text: "困难不会让我轻易放弃" },
    ],
    bands: [
      { min: 0, max: 6, level: "韧性偏低", recommendation: "建议先从小目标开始，逐步建立可复制的成功体验。" },
      { min: 7, max: 12, level: "韧性一般", recommendation: "建议通过规律复盘，把“应对有效动作”沉淀成习惯。" },
      { min: 13, max: 18, level: "韧性良好", recommendation: "你已有较好恢复力，建议继续强化稳定支持系统。" },
      { min: 19, max: 24, level: "韧性突出", recommendation: "可把你的应对经验输出为个人方法论，持续放大优势。" },
    ],
  },
  self_esteem: {
    type: "self_esteem",
    name: "自尊水平",
    shortName: "自尊水平",
    category: "professional",
    description: "评估自我价值感与自我接纳程度。",
    estimatedMinutes: 2,
    options: UNIFIED_OPTIONS,
    questions: [
      { id: "esteem-1", text: "我认为自己是有价值的人" },
      { id: "esteem-2", text: "我对自己的能力有信心" },
      { id: "esteem-3", text: "我总体上满意自己" },
      { id: "esteem-4", text: "我认为自己有许多优点" },
      { id: "esteem-5", text: "我觉得自己值得被尊重" },
      { id: "esteem-6", text: "我相信自己可以取得成就" },
    ],
    bands: [
      { min: 0, max: 6, level: "自尊偏低", recommendation: "建议从“能力证据清单”开始，重建稳定自我评价。" },
      { min: 7, max: 12, level: "自尊一般", recommendation: "建议持续记录成长反馈，减少单次挫折的全盘否定。" },
      { min: 13, max: 18, level: "自尊良好", recommendation: "整体自我价值感较稳，可继续推进中长期挑战。" },
      { min: 19, max: 24, level: "自尊稳健", recommendation: "建议把优势能力用于带动团队或长期目标建设。" },
    ],
  },
  social_anxiety: {
    type: "social_anxiety",
    name: "社交焦虑",
    shortName: "社交焦虑",
    category: "professional",
    description: "评估社交场景中的紧张和回避水平。",
    estimatedMinutes: 2,
    options: UNIFIED_OPTIONS,
    questions: [
      { id: "sa-1", text: "在陌生人面前讲话让我紧张" },
      { id: "sa-2", text: "我担心别人对我的评价" },
      { id: "sa-3", text: "在群体中我感到不自在" },
      { id: "sa-4", text: "我会避免一些社交活动" },
      { id: "sa-5", text: "我害怕说错话" },
      { id: "sa-6", text: "社交场合让我压力很大" },
    ],
    bands: [
      { min: 0, max: 6, level: "社交焦虑较低", recommendation: "你在社交中的紧张度较低，可持续扩展积极互动。" },
      { min: 7, max: 12, level: "轻度社交焦虑", recommendation: "建议从低压力社交场景开始，逐步增加暴露强度。" },
      { min: 13, max: 18, level: "中度社交焦虑", recommendation: "建议配合认知重构和行为练习，减少回避循环。" },
      { min: 19, max: 24, level: "高社交焦虑", recommendation: "建议尽快寻求专业支持，建立结构化干预方案。" },
    ],
  },
  emotion_regulation: {
    type: "emotion_regulation",
    name: "情绪调节能力",
    shortName: "情绪调节",
    category: "professional",
    description: "评估识别、理解与管理情绪的能力。",
    estimatedMinutes: 2,
    options: UNIFIED_OPTIONS,
    reverseScore: true,
    questions: [
      { id: "reg-1", text: "当情绪不好时我能找到方法调整" },
      { id: "reg-2", text: "我能识别自己的情绪" },
      { id: "reg-3", text: "我能用健康方式释放压力" },
      { id: "reg-4", text: "我不会被负面情绪困扰太久" },
      { id: "reg-5", text: "我能理解情绪背后的原因" },
      { id: "reg-6", text: "我能冷静处理情绪问题" },
    ],
    bands: [
      { min: 0, max: 6, level: "调节能力稳定", recommendation: "你已有较好的调节能力，建议保持并持续练习。" },
      { min: 7, max: 12, level: "轻度调节困难", recommendation: "建议固定情绪记录与呼吸训练，增强识别与恢复。" },
      { min: 13, max: 18, level: "中度调节困难", recommendation: "建议系统练习情绪识别-重评-行动三步法。" },
      { min: 19, max: 24, level: "明显调节困难", recommendation: "建议优先寻求专业支持，建立个性化调节策略。" },
    ],
  },
  social_battery: {
    type: "social_battery",
    name: "社交电量测试",
    shortName: "社交电量",
    category: "fun",
    description: "看看你是高社交能量，还是更偏独处恢复。",
    estimatedMinutes: 2,
    options: UNIFIED_OPTIONS,
    questions: [
      { id: "battery-1", text: "和朋友聊天会让我精力增加" },
      { id: "battery-2", text: "热闹聚会让我感到兴奋" },
      { id: "battery-3", text: "长时间独处让我觉得无聊" },
      { id: "battery-4", text: "社交活动让我恢复能量" },
      { id: "battery-5", text: "我喜欢认识新朋友" },
      { id: "battery-6", text: "聚会结束后我仍然精力充沛" },
    ],
    bands: [
      { min: 0, max: 8, level: "偏独处型", recommendation: "你更依赖独处恢复，建议保留稳定的个人空间。" },
      { min: 9, max: 16, level: "平衡型", recommendation: "你在社交与独处间较平衡，注意按场景调节节奏。" },
      { min: 17, max: 24, level: "高社交能量", recommendation: "你在互动中更易充能，可多参与合作型活动。" },
    ],
  },
  procrastination_type: {
    type: "procrastination_type",
    name: "拖延类型测试",
    shortName: "拖延类型",
    category: "fun",
    description: "识别你常见的拖延模式与启动方式。",
    estimatedMinutes: 2,
    options: UNIFIED_OPTIONS,
    questions: [
      { id: "procrastination-1", text: "我常把任务拖到最后" },
      { id: "procrastination-2", text: "我即使有时间也会推迟开始" },
      { id: "procrastination-3", text: "截止日期临近效率最高" },
      { id: "procrastination-4", text: "我常因为拖延而焦虑" },
      { id: "procrastination-5", text: "我会先做其他事情再开始任务" },
      { id: "procrastination-6", text: "我习惯等“状态好了再做”" },
    ],
    bands: [
      { min: 0, max: 8, level: "先行执行型", recommendation: "你的启动能力较稳，继续保持任务前置策略。" },
      { min: 9, max: 16, level: "压力启动型", recommendation: "你更依赖截止压力，建议提前设置外部里程碑。" },
      { min: 17, max: 24, level: "拖延循环型", recommendation: "建议每天只设一个最小启动动作，先做再优化。" },
    ],
  },
  learning_motivation: {
    type: "learning_motivation",
    name: "学习动力类型",
    shortName: "学习动力",
    category: "fun",
    description: "了解你的学习驱动力来源与持续方式。",
    estimatedMinutes: 2,
    options: UNIFIED_OPTIONS,
    questions: [
      { id: "motivation-1", text: "我学习是因为对知识感兴趣" },
      { id: "motivation-2", text: "我喜欢设定学习目标" },
      { id: "motivation-3", text: "好成绩会让我更努力" },
      { id: "motivation-4", text: "我愿意主动探索新知识" },
      { id: "motivation-5", text: "我喜欢挑战困难课程" },
      { id: "motivation-6", text: "我会为学习制定计划" },
    ],
    bands: [
      { min: 0, max: 8, level: "外部驱动型", recommendation: "可通过明确奖励和反馈机制稳定学习动力。" },
      { min: 9, max: 16, level: "平衡成长型", recommendation: "你具备稳定成长基础，建议持续优化学习系统。" },
      { min: 17, max: 24, level: "内驱目标型", recommendation: "你的内在动力较强，适合推进长期进阶目标。" },
    ],
  },
  emotion_expression: {
    type: "emotion_expression",
    name: "情绪表达方式",
    shortName: "情绪表达",
    category: "fun",
    description: "看看你更倾向直接表达，还是内在压抑。",
    estimatedMinutes: 2,
    options: UNIFIED_OPTIONS,
    reverseQuestionIndexes: [1, 3, 5],
    questions: [
      { id: "expression-1", text: "我会直接表达自己的情绪" },
      { id: "expression-2", text: "我倾向把情绪藏在心里" },
      { id: "expression-3", text: "我习惯和朋友分享感受" },
      { id: "expression-4", text: "我会压抑情绪" },
      { id: "expression-5", text: "我能清楚表达自己的想法" },
      { id: "expression-6", text: "我不太喜欢谈论情绪" },
    ],
    bands: [
      { min: 0, max: 8, level: "内隐保留型", recommendation: "可先在安全关系中练习低风险表达，逐步提升舒适度。" },
      { min: 9, max: 16, level: "平衡表达型", recommendation: "你在表达与保留间较平衡，可继续强化情绪沟通。" },
      { min: 17, max: 24, level: "开放表达型", recommendation: "你的表达主动性较高，建议继续保持边界感与共情。" },
    ],
  },
  conflict_style: {
    type: "conflict_style",
    name: "冲突处理方式",
    shortName: "冲突处理",
    category: "fun",
    description: "识别你在争执场景中的默认应对风格。",
    estimatedMinutes: 2,
    options: UNIFIED_OPTIONS,
    questions: [
      { id: "conflict-1", text: "发生争执时我倾向主动沟通" },
      { id: "conflict-2", text: "我会尽量避免冲突" },
      { id: "conflict-3", text: "我愿意倾听他人的观点" },
      { id: "conflict-4", text: "我希望找到双方都能接受的方案" },
      { id: "conflict-5", text: "我有时会坚持自己的立场" },
      { id: "conflict-6", text: "我不喜欢争论" },
    ],
    bands: [
      { min: 0, max: 6, level: "回避型", recommendation: "你倾向先避开冲突，可练习表达核心诉求与边界。" },
      { min: 7, max: 12, level: "折中型", recommendation: "你重视关系平衡，建议明确底线避免过度妥协。" },
      { min: 13, max: 18, level: "合作型", recommendation: "你偏向共赢协作，可继续强化结构化沟通能力。" },
      { min: 19, max: 24, level: "竞争型", recommendation: "你更强调立场推进，建议增加倾听以提升长期关系质量。" },
    ],
  },
  emotion_recovery: {
    type: "emotion_recovery",
    name: "情绪恢复方式",
    shortName: "情绪恢复",
    category: "fun",
    description: "识别你更有效的情绪恢复渠道。",
    estimatedMinutes: 2,
    options: UNIFIED_OPTIONS,
    questions: [
      { id: "recovery-1", text: "和朋友聊天能让我恢复心情" },
      { id: "recovery-2", text: "运动可以改善我的情绪" },
      { id: "recovery-3", text: "独处能让我放松" },
      { id: "recovery-4", text: "我喜欢通过兴趣爱好调节情绪" },
      { id: "recovery-5", text: "音乐或娱乐可以让我恢复状态" },
      { id: "recovery-6", text: "我会寻找新的活动转移注意力" },
    ],
    bands: [
      { min: 0, max: 8, level: "单一恢复型", recommendation: "可尝试增加至少 1 种备用恢复方式，降低单点依赖。" },
      { min: 9, max: 16, level: "混合恢复型", recommendation: "你已有多种恢复手段，建议固定到日程中稳定执行。" },
      { min: 17, max: 24, level: "主动恢复型", recommendation: "你的恢复行动力较强，可继续优化高效组合策略。" },
    ],
  },
  schedule_persona: {
    type: "schedule_persona",
    name: "作息型人格",
    shortName: "作息人格",
    category: "fun",
    description: "判断你是早鸟、夜猫还是中间型作息。",
    estimatedMinutes: 2,
    options: UNIFIED_OPTIONS,
    reverseQuestionIndexes: [0, 5],
    questions: [
      { id: "schedule-1", text: "我早晨精力充沛" },
      { id: "schedule-2", text: "我晚上效率最高" },
      { id: "schedule-3", text: "我习惯晚睡" },
      { id: "schedule-4", text: "早起对我来说困难" },
      { id: "schedule-5", text: "我夜间更有灵感" },
      { id: "schedule-6", text: "上午我状态最好" },
    ],
    bands: [
      { min: 0, max: 7, level: "早鸟型", recommendation: "建议把高认知任务放在上午，最大化效率。" },
      { min: 8, max: 16, level: "中间型", recommendation: "你的节律较平衡，重点是保持稳定睡眠窗口。" },
      { min: 17, max: 24, level: "夜猫子型", recommendation: "建议避免持续熬夜透支，逐步建立可持续晚间节律。" },
    ],
  },
  decision_style: {
    type: "decision_style",
    name: "决策风格",
    shortName: "决策风格",
    category: "fun",
    description: "了解你在决策时更偏分析还是直觉。",
    estimatedMinutes: 2,
    options: UNIFIED_OPTIONS,
    questions: [
      { id: "decision-1", text: "我做决定前会分析信息" },
      { id: "decision-2", text: "我相信自己的直觉" },
      { id: "decision-3", text: "我做决定比较慢" },
      { id: "decision-4", text: "我会询问别人意见" },
      { id: "decision-5", text: "我喜欢快速决定" },
      { id: "decision-6", text: "我会反复思考不同选择" },
    ],
    bands: [
      { min: 0, max: 8, level: "审慎分析型", recommendation: "你的分析深度较高，注意避免过度犹豫。" },
      { min: 9, max: 16, level: "平衡决策型", recommendation: "你兼顾理性与直觉，适合复杂场景决策。" },
      { min: 17, max: 24, level: "直觉快决型", recommendation: "你的决策速度较快，建议关键问题补一轮校验。" },
    ],
  },
  focus_style: {
    type: "focus_style",
    name: "专注力类型",
    shortName: "专注力",
    category: "fun",
    description: "评估你的专注稳定性与干扰敏感度。",
    estimatedMinutes: 2,
    options: UNIFIED_OPTIONS,
    reverseQuestionIndexes: [0, 3, 5],
    questions: [
      { id: "focus-1", text: "我可以长时间专注" },
      { id: "focus-2", text: "我容易被手机或消息打断" },
      { id: "focus-3", text: "我习惯同时做多件事情" },
      { id: "focus-4", text: "我需要安静环境才能专注" },
      { id: "focus-5", text: "我很容易分心" },
      { id: "focus-6", text: "我喜欢一次只做一件事" },
    ],
    bands: [
      { min: 0, max: 8, level: "深度专注型", recommendation: "你的专注能力较稳，可继续使用单任务推进法。" },
      { min: 9, max: 16, level: "情境专注型", recommendation: "建议优化环境和时间块，减少外部打断。" },
      { min: 17, max: 24, level: "易分心型", recommendation: "建议先做 15 分钟短时专注，逐步提升持续时长。" },
    ],
  },
  animal_personality: {
    type: "animal_personality",
    name: "心理动物人格",
    shortName: "动物人格",
    category: "fun",
    description: "用趣味方式识别你的心理行为风格。",
    estimatedMinutes: 2,
    options: UNIFIED_OPTIONS,
    questions: [
      { id: "animal-1", text: "我喜欢慢节奏生活" },
      { id: "animal-2", text: "我对情绪变化很敏感" },
      { id: "animal-3", text: "我在社交中很活跃" },
      { id: "animal-4", text: "我更喜欢独立行动" },
      { id: "animal-5", text: "我观察力很强" },
      { id: "animal-6", text: "我比较温和稳定" },
    ],
    bands: [
      { min: 0, max: 6, level: "熊猫型", recommendation: "你更温和稳定，适合在低压环境下持续输出。" },
      { min: 7, max: 12, level: "海豚型", recommendation: "你更敏感细腻，建议通过结构化节奏保持能量。" },
      { min: 13, max: 18, level: "猫头鹰型", recommendation: "你有较强观察与洞察优势，适合深度型任务。" },
      { min: 19, max: 24, level: "狐狸型", recommendation: "你更灵活主动，适合高变化场景和快速协作。" },
    ],
  },
};

const SCALE_ALIASES: Record<string, ScaleType> = {
  phq2: "depression_state",
  phq9: "depression_state",
  gad2: "anxiety_level",
  gad7: "anxiety_level",
  isi: "sleep_quality",
  stress_index: "stress_perception",
  burnout_index: "study_burnout",
  personality_style: "animal_personality",
  procrastination_index: "procrastination_type",
};

const CATEGORY_LABEL: Record<ScaleCategory, string> = {
  professional: "专业心理",
  fun: "趣味心理",
};

const CATEGORY_TIPS: Record<ScaleCategory, string> = {
  professional: "用于分层筛查和状态评估，结果仅供参考，不替代医学诊断。",
  fun: "适合大学生探索风格与状态，用于自我觉察与行动参考。",
};

const SCALE_ORDER: ScaleType[] = [
  "depression_state",
  "anxiety_level",
  "sleep_quality",
  "stress_perception",
  "study_burnout",
  "wellbeing",
  "resilience",
  "self_esteem",
  "social_anxiety",
  "emotion_regulation",
  "social_battery",
  "procrastination_type",
  "learning_motivation",
  "emotion_expression",
  "conflict_style",
  "emotion_recovery",
  "schedule_persona",
  "decision_style",
  "focus_style",
  "animal_personality",
];

function normalizeScaleIntent(raw?: string): ScaleType | null {
  const value = String(raw || "").trim().toLowerCase();
  if (!value) {
    return null;
  }
  if (value in SCALE_DEFINITIONS) {
    return value as ScaleType;
  }
  return SCALE_ALIASES[value] ?? null;
}

function resolveBand(score: number, bands: ScaleBand[]): ScaleBand {
  const matched = bands.find((band) => score >= band.min && score <= band.max);
  return matched ?? bands[bands.length - 1];
}

function computeResult(definition: ScaleDefinition, answers: number[]): ScaleAssessmentResult {
  const reverseSet = new Set(definition.reverseQuestionIndexes ?? []);
  const normalizedScores = answers.map((raw, idx) => {
    const bounded = Math.max(0, Math.min(4, raw));
    if (definition.reverseScore || reverseSet.has(idx)) {
      return 4 - bounded;
    }
    return bounded;
  });

  const total = normalizedScores.reduce((sum, value) => sum + value, 0);
  const band = resolveBand(total, definition.bands);
  const categoryLabel = CATEGORY_LABEL[definition.category];

  return {
    scaleType: definition.type,
    scaleName: definition.name,
    category: definition.category,
    categoryLabel,
    score: total,
    level: band.level,
    recommendation: band.recommendation,
    summary: `${definition.shortName}得分 ${total} 分，结果：${band.level}`,
  };
}

export function ScaleAssessment({ onClose, initialScaleIntent, onComplete }: ScaleAssessmentProps) {
  const normalizedIntent = normalizeScaleIntent(initialScaleIntent);
  const initialScale = normalizedIntent ?? "social_battery";
  const [stage, setStage] = useState<Stage>(normalizedIntent ? "questionnaire" : "catalog");
  const [selectedScale, setSelectedScale] = useState<ScaleType>(initialScale);
  const [activeCategory, setActiveCategory] = useState<ScaleCategory>(
    SCALE_DEFINITIONS[initialScale].category,
  );
  const [questionIndex, setQuestionIndex] = useState(0);
  const [answers, setAnswers] = useState<number[]>([]);
  const [result, setResult] = useState<ScaleAssessmentResult | null>(null);

  const scaleList = useMemo(
    () =>
      SCALE_ORDER.map((type) => SCALE_DEFINITIONS[type]).filter(
        (item) => item.category === activeCategory,
      ),
    [activeCategory],
  );

  const definition = SCALE_DEFINITIONS[selectedScale];
  const totalQuestions = definition.questions.length;
  const currentQuestion = definition.questions[questionIndex];
  const answeredCount = answers.filter((value) => value >= 0).length;
  const progress = stage === "questionnaire" ? ((questionIndex + 1) / totalQuestions) * 100 : 0;

  const startScale = () => {
    setQuestionIndex(0);
    setAnswers(Array.from({ length: totalQuestions }, () => -1));
    setResult(null);
    setStage("questionnaire");
  };

  const handleSelectOption = (score: number) => {
    const nextAnswers = [...answers];
    nextAnswers[questionIndex] = score;
    setAnswers(nextAnswers);

    if (questionIndex >= totalQuestions - 1) {
      setResult(computeResult(definition, nextAnswers));
      setStage("result");
      return;
    }
    setQuestionIndex((prev) => prev + 1);
  };

  const goPrevious = () => {
    if (questionIndex > 0) {
      setQuestionIndex((prev) => prev - 1);
    }
  };

  const switchCategory = (category: ScaleCategory) => {
    setActiveCategory(category);
    const firstScale = SCALE_ORDER.map((type) => SCALE_DEFINITIONS[type]).find(
      (item) => item.category === category,
    );
    if (firstScale) {
      setSelectedScale(firstScale.type);
    }
    setStage("catalog");
    setResult(null);
  };

  const complete = () => {
    if (result && onComplete) {
      onComplete(result);
      return;
    }
    onClose();
  };

  return (
    <div className="flex h-full flex-col bg-slate-50">
      <div className="sticky top-0 z-10 flex items-center justify-between bg-slate-50 px-5 pb-3">
        <div className="flex items-center gap-2">
          {stage === "questionnaire" ? (
            <button
              onClick={goPrevious}
              className="rounded-full p-1.5 text-slate-500 transition-colors hover:bg-slate-200"
              disabled={questionIndex === 0}
            >
              <ArrowLeft className="h-4 w-4" />
            </button>
          ) : null}
          <h2 className="flex items-center gap-2 text-xl font-bold text-slate-800">
            <ClipboardList className="h-5 w-5 text-indigo-500" />
            量表工具
          </h2>
        </div>
        <button
          onClick={onClose}
          className="rounded-full p-2 text-slate-400 transition-colors hover:bg-slate-200"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      {stage === "catalog" && (
        <div className="flex-1 space-y-4 overflow-y-auto px-5 pb-8">
          <div className="rounded-2xl bg-white p-4 shadow-sm">
            <div className="mb-3 grid grid-cols-2 rounded-xl bg-slate-100 p-1">
              {(Object.keys(CATEGORY_LABEL) as ScaleCategory[]).map((category) => (
                <button
                  key={category}
                  onClick={() => switchCategory(category)}
                  className={cn(
                    "rounded-lg px-3 py-2 text-sm font-medium transition-colors",
                    activeCategory === category
                      ? "bg-indigo-500 text-white shadow-sm"
                      : "text-slate-600 hover:bg-slate-200",
                  )}
                >
                  {CATEGORY_LABEL[category]}
                </button>
              ))}
            </div>
            <p className="text-xs text-slate-500">{CATEGORY_TIPS[activeCategory]}</p>
          </div>

          <div className="space-y-3">
            {scaleList.map((scale) => (
              <button
                key={scale.type}
                onClick={() => setSelectedScale(scale.type)}
                className={cn(
                  "w-full rounded-2xl border bg-white p-4 text-left transition-all",
                  selectedScale === scale.type
                    ? "border-indigo-300 shadow-sm shadow-indigo-100"
                    : "border-slate-200 hover:border-slate-300",
                )}
              >
                <div className="mb-1 flex items-center justify-between">
                  <div className="font-semibold text-slate-800">{scale.name}</div>
                  <span className="text-xs text-slate-500">{scale.questions.length} 题</span>
                </div>
                <p className="text-xs leading-relaxed text-slate-600">{scale.description}</p>
                <div className="mt-2 text-xs text-slate-400">预计 {scale.estimatedMinutes} 分钟</div>
              </button>
            ))}
          </div>

          <button
            onClick={startScale}
            className="w-full rounded-2xl bg-indigo-500 px-4 py-3 text-sm font-semibold text-white transition-colors hover:bg-indigo-600"
          >
            开始量表
          </button>
        </div>
      )}

      {stage === "questionnaire" && (
        <div className="flex-1 overflow-y-auto px-5 pb-8">
          <div className="mb-4 rounded-2xl bg-white p-4 shadow-sm">
            <div className="mb-2 flex items-center justify-between text-xs text-slate-500">
              <span>{definition.name}</span>
              <span>
                {questionIndex + 1}/{totalQuestions}
              </span>
            </div>
            <div className="h-2 w-full rounded-full bg-slate-100">
              <div
                className="h-2 rounded-full bg-indigo-500 transition-all duration-300"
                style={{ width: `${Math.max(progress, 8)}%` }}
              />
            </div>
          </div>

          <div className="mb-4 rounded-2xl bg-white p-5 shadow-sm">
            <div className="mb-2 text-xs text-slate-500">第 {questionIndex + 1} 题</div>
            <div className="text-[15px] font-medium leading-relaxed text-slate-800">{currentQuestion.text}</div>
          </div>

          <div className="space-y-3">
            {definition.options.map((option) => {
              const selected = answers[questionIndex] === option.score;
              return (
                <button
                  key={`${currentQuestion.id}-${option.score}`}
                  onClick={() => handleSelectOption(option.score)}
                  className={cn(
                    "w-full rounded-xl border px-4 py-3 text-left text-sm transition-all",
                    selected
                      ? "border-indigo-400 bg-indigo-50 text-indigo-700"
                      : "border-slate-200 bg-white text-slate-700 hover:border-slate-300",
                  )}
                >
                  {option.label}
                </button>
              );
            })}
          </div>

          <p className="mt-4 text-center text-xs text-slate-400">已作答 {answeredCount} / {totalQuestions}</p>
        </div>
      )}

      {stage === "result" && result && (
        <div className="flex flex-1 flex-col items-center overflow-y-auto px-5 pb-8">
          <div className="mb-4 mt-2 flex h-20 w-20 items-center justify-center rounded-full bg-emerald-100 text-emerald-500">
            <CheckCircle2 className="h-10 w-10" />
          </div>
          <div className="w-full max-w-md rounded-2xl border border-emerald-100 bg-white p-5 shadow-sm">
            <div className="mb-1 text-sm text-slate-500">
              {result.categoryLabel} · {result.scaleName}
            </div>
            <div className="text-2xl font-bold text-slate-800">{result.score} 分</div>
            <div className="mt-2 inline-flex rounded-full bg-emerald-50 px-3 py-1 text-xs font-medium text-emerald-700">
              结果：{result.level}
            </div>
            <div className="mt-4 text-sm leading-relaxed text-slate-700">{result.recommendation}</div>
            <div className="mt-4 rounded-xl border border-amber-100 bg-amber-50 px-3 py-2 text-xs text-amber-700">
              该测评仅用于自我觉察与状态参考，不作为临床诊断依据。
            </div>
          </div>

          <div className="mt-5 flex w-full max-w-md flex-col gap-2">
            <button
              onClick={complete}
              className="w-full rounded-xl bg-indigo-500 px-4 py-3 text-sm font-semibold text-white transition-colors hover:bg-indigo-600"
            >
              完成并返回对话
            </button>
            <button
              onClick={startScale}
              className="w-full rounded-xl border border-slate-200 bg-white px-4 py-3 text-sm font-medium text-slate-700 transition-colors hover:bg-slate-100"
            >
              重新测一次
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

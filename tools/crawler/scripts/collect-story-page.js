const fs = require("node:fs");
const path = require("node:path");
const { BrowserManager } = require("../src/browser-manager");
const { WikiClient } = require("../src/wiki-client");
const { StoryParser } = require("../src/story-parser");
const { StoryCollector } = require("../src/story-collector");

const HOME_URL = "https://f7d.huijiwiki.com/wiki/%E9%A6%96%E9%A1%B5";
const MANUAL_CORRECTIONS_PATH = path.resolve(
  __dirname,
  "..",
  "..",
  "knowledge",
  "data",
  "story_manual_corrections_v0.1.json"
);

// 人工确认与自动采集分层保存：不存在校正文件时仍可照常采集普通页面。
function loadManualPageAnnotation(pageTitle) {
  if (!fs.existsSync(MANUAL_CORRECTIONS_PATH)) {
    return {};
  }

  const corrections = JSON.parse(fs.readFileSync(MANUAL_CORRECTIONS_PATH, "utf8"));
  return corrections.page_annotations?.[pageTitle] || {};
}
// 默认仍处理单页；传入 --batch 时在同一浏览器会话中按顺序处理多个明确页面。
// 批量模式只复用会话，不发现或扩展页面范围，因此仍符合“禁止全站同步”的采集原则。
const commandArgs = process.argv.slice(2);
const batchMode = commandArgs[0] === "--batch";
const titles = batchMode
  ? commandArgs.slice(1).map((value) => value.trim()).filter(Boolean)
  : [commandArgs.join(" ").trim() || "正轨的箱庭/剧情/第七天"];

if (titles.length === 0) {
  throw new Error("批量采集模式至少需要提供一个明确的 Wiki 页面标题。");
}

// 部分第一天和最终日页面以结局名作为 Wiki 路径前缀，但叙事上仍属于其母主线。
// 在采集阶段统一回填母路线，避免 raw、clean 和 SQLite 把结局名误登记成新的剧情路线。
const PAGE_CONTEXTS = new Map([
  ["牺牲的意义/剧情/最终日", { route: "正轨的箱庭", chapter: "主线剧情 1", day: "最终日（牺牲的意义）" }],
  ["箱庭风景/剧情/最终日", { route: "正轨的箱庭", chapter: "主线剧情 1", day: "最终日（箱庭风景）" }],
  ["终结/剧情/最终日", { route: "正轨的箱庭", chapter: "主线剧情 1", day: "最终日（终结）" }],
  ["两个人的旅途/剧情/第一天", { route: "无垢的人偶", chapter: "主线剧情 2", day: "第一天（两个人的旅途）" }],
  ["永恒的终焉/剧情/第一天", { route: "无垢的人偶", chapter: "主线剧情 2", day: "第一天（永恒的终焉）" }],
  ["两个人的旅途/剧情/最终日", { route: "无垢的人偶", chapter: "主线剧情 2", day: "最终日（两个人的旅途）" }],
  ["永恒的终焉/剧情/最终日", { route: "无垢的人偶", chapter: "主线剧情 2", day: "最终日（永恒的终焉）" }],
  ["深蓝之星/剧情/最终日", { route: "避世的方舟", chapter: "主线剧情 3", day: "最终日（深蓝之星）" }],
  ["黑暗中的身影/剧情/最终日", { route: "避世的方舟", chapter: "主线剧情 3", day: "最终日（黑暗中的身影）" }],
  ["终结（避世的方舟）/剧情/最终日", { route: "避世的方舟", chapter: "主线剧情 3", day: "最终日（终结）" }],
  // “深渊的步伐”从第三天起存在独立的“被抛下的人”页面分支。
  // 这些页面虽然不再使用母路线作为路径前缀，仍必须统一归档到主线剧情 4。
  ["被抛下的人/剧情/第三天", { route: "深渊的步伐", chapter: "主线剧情 4", day: "第三天（被抛下的人）" }],
  ["被抛下的人/剧情/第二天", { route: "深渊的步伐", chapter: "主线剧情 4", day: "第二天（被抛下的人）" }],
  ["被抛下的人/剧情/第一天", { route: "深渊的步伐", chapter: "主线剧情 4", day: "第一天（被抛下的人）" }],
  ["被抛下的人/剧情/最终日", { route: "深渊的步伐", chapter: "主线剧情 4", day: "最终日（被抛下的人）" }],
  ["神的棋盘/剧情/最终日", { route: "深渊的步伐", chapter: "主线剧情 4", day: "最终日（神的棋盘）" }],
  ["零的故事/剧情/最终日", { route: "深渊的步伐", chapter: "主线剧情 4", day: "最终日（零的故事）" }],
  // 三个特殊灭世页面属于本路线的失败状态，不应误登记为独立主线或普通结局。
  ["深渊的步伐/剧情/特殊灭世1", { route: "深渊的步伐", chapter: "主线剧情 4", day: "特殊灭世 1（研究所被中央庭攻占）" }],
  ["深渊的步伐/剧情/特殊灭世2", { route: "深渊的步伐", chapter: "主线剧情 4", day: "特殊灭世 2（剧情战失败）" }],
  ["深渊的步伐/剧情/特殊灭世3", { route: "深渊的步伐", chapter: "主线剧情 4", day: "特殊灭世 3（被抛下的人要求未达成）" }],
  // “飘零的自由者”拥有三个独立最终日页面；结局名不是新的主线路线。
  // “记忆的种子/剧情/主线剧情”是结局相关补充正文，单独归档以免误作普通日期页。
  ["记忆的种子/剧情/主线剧情", { route: "飘零的自由者", chapter: "主线剧情 5", day: "主线剧情补充（记忆的种子）" }],
  ["记忆的种子/剧情/最终日", { route: "飘零的自由者", chapter: "主线剧情 5", day: "最终日（记忆的种子）" }],
  ["两个人的城市/剧情/最终日", { route: "飘零的自由者", chapter: "主线剧情 5", day: "最终日（两个人的城市）" }],
  ["终结（飘零的自由者）/剧情/最终日", { route: "飘零的自由者", chapter: "主线剧情 5", day: "最终日（终结）" }],
  // 主线剧情 6：护佑与毁灭的羽翼
  ["纯白的救济/剧情/第四天", { route: "护佑与毁灭的羽翼", chapter: "主线剧情 6", day: "第四天（纯白的救济）" }],
  ["纯白的救济/剧情/第三天", { route: "护佑与毁灭的羽翼", chapter: "主线剧情 6", day: "第三天（纯白的救济）" }],
  ["纯白的救济/剧情/第二天", { route: "护佑与毁灭的羽翼", chapter: "主线剧情 6", day: "第二天（纯白的救济）" }],
  ["纯白的救济/剧情/第一天", { route: "护佑与毁灭的羽翼", chapter: "主线剧情 6", day: "第一天（纯白的救济）" }],
  ["纯白的救济/剧情/最终日", { route: "护佑与毁灭的羽翼", chapter: "主线剧情 6", day: "最终日（纯白的救济）" }],
  ["漆黑的终音/剧情/第四天", { route: "护佑与毁灭的羽翼", chapter: "主线剧情 6", day: "第四天（漆黑的终音）" }],
  ["漆黑的终音/剧情/第三天", { route: "护佑与毁灭的羽翼", chapter: "主线剧情 6", day: "第三天（漆黑的终音）" }],
  ["漆黑的终音/剧情/第二天", { route: "护佑与毁灭的羽翼", chapter: "主线剧情 6", day: "第二天（漆黑的终音）" }],
  ["漆黑的终音/剧情/第一天", { route: "护佑与毁灭的羽翼", chapter: "主线剧情 6", day: "第一天（漆黑的终音）" }],
  ["漆黑的终音/剧情/最终日", { route: "护佑与毁灭的羽翼", chapter: "主线剧情 6", day: "最终日（漆黑的终音）" }],
  ["折翼残响/剧情/第一天", { route: "护佑与毁灭的羽翼", chapter: "主线剧情 6", day: "第一天（折翼残响）" }],
  ["折翼残响/剧情/最终日", { route: "护佑与毁灭的羽翼", chapter: "主线剧情 6", day: "最终日（折翼残响）" }],
  // 主线剧情 7：育种者之章
  ["庇护之树/剧情/第一天", { route: "育种者之章", chapter: "主线剧情 7", day: "第一天（庇护之树）" }],
  ["庇护之树/剧情/最终日", { route: "育种者之章", chapter: "主线剧情 7", day: "最终日（庇护之树）" }],
  ["神之嘲讽/剧情/第一天", { route: "育种者之章", chapter: "主线剧情 7", day: "第一天（神之嘲讽）" }],
  ["神之嘲讽/剧情/最终日", { route: "育种者之章", chapter: "主线剧情 7", day: "最终日（神之嘲讽）" }],
  // 主线剧情 8：撕裂血月的猎犬
  ["黄昏黎明/剧情/第一天", { route: "撕裂血月的猎犬", chapter: "主线剧情 8", day: "第一天（黄昏黎明）" }],
  ["守夜人/剧情/第一天", { route: "撕裂血月的猎犬", chapter: "主线剧情 8", day: "第一天（守夜人）" }],
  ["黄昏的祈祷者/剧情/最终日", { route: "撕裂血月的猎犬", chapter: "主线剧情 8", day: "最终日（黄昏的祈祷者）" }],
  ["黎明的见证者/剧情/最终日", { route: "撕裂血月的猎犬", chapter: "主线剧情 8", day: "最终日（黎明的见证者）" }],
  ["守夜人/剧情/最终日", { route: "撕裂血月的猎犬", chapter: "主线剧情 8", day: "最终日（守夜人）" }],
  ["子夜的毁灭者/剧情/没有完成任何任务/最终日", { route: "撕裂血月的猎犬", chapter: "主线剧情 8", day: "最终日（子夜的毁灭者）" }],
  // 主线剧情 9：庭月棋声
  ["没有你的世界/剧情/第一天", { route: "庭月棋声", chapter: "主线剧情 9", day: "第一天（没有你的世界）" }],
  ["没有你的世界/剧情/最终日", { route: "庭月棋声", chapter: "主线剧情 9", day: "最终日（没有你的世界）" }],
  ["紧紧相握的双手/剧情/第一天", { route: "庭月棋声", chapter: "主线剧情 9", day: "第一天（紧紧相握的双手）" }],
  ["紧紧相握的双手/剧情/最终日", { route: "庭月棋声", chapter: "主线剧情 9", day: "最终日（紧紧相握的双手）" }],
  ["觐见神明之人/剧情/第一天", { route: "庭月棋声", chapter: "主线剧情 9", day: "第一天（觐见神明之人）" }],
  ["觐见神明之人/剧情/最终日", { route: "庭月棋声", chapter: "主线剧情 9", day: "最终日（觐见神明之人）" }],
  // 主线剧情 10：般若之怒
  ["轮回/剧情/第一天", { route: "般若之怒", chapter: "主线剧情 10", day: "第一天（轮回）" }],
  ["轮回/剧情/最终日", { route: "般若之怒", chapter: "主线剧情 10", day: "最终日（轮回）" }],
  ["业火/剧情/第一天", { route: "般若之怒", chapter: "主线剧情 10", day: "第一天（业火）" }],
  ["业火/剧情/最终日", { route: "般若之怒", chapter: "主线剧情 10", day: "最终日（业火）" }],
  ["轮回/剧情/特殊灭世", { route: "般若之怒", chapter: "主线剧情 10", day: "特殊灭世（轮回）" }],
  ["业火/剧情/特殊灭世", { route: "般若之怒", chapter: "主线剧情 10", day: "特殊灭世（业火）" }],
  ["业火/剧情/特殊灭世1", { route: "般若之怒", chapter: "主线剧情 10", day: "特殊灭世 1（业火）" }],
  // “箱庭之钥”从第三天起分化为“神之一闪”“白夜之笼”“神明坠落”三条分支及各自终结线。
  ["神之一闪/剧情/第三天", { route: "箱庭之钥", chapter: "主线剧情 11", day: "第三天（神之一闪）" }],
  ["神之一闪/剧情/第二天", { route: "箱庭之钥", chapter: "主线剧情 11", day: "第二天（神之一闪）" }],
  ["神之一闪/剧情/第一天", { route: "箱庭之钥", chapter: "主线剧情 11", day: "第一天（神之一闪）" }],
  ["神之一闪/剧情/最终日", { route: "箱庭之钥", chapter: "主线剧情 11", day: "最终日（神之一闪）" }],
  ["终结(神之一闪)/剧情/第一天", { route: "箱庭之钥", chapter: "主线剧情 11", day: "第一天（终结·神之一闪）" }],
  ["终结(神之一闪)/剧情/最终日", { route: "箱庭之钥", chapter: "主线剧情 11", day: "最终日（终结·神之一闪）" }],
  ["白夜之笼/剧情/第三天", { route: "箱庭之钥", chapter: "主线剧情 11", day: "第三天（白夜之笼）" }],
  ["白夜之笼/剧情/第二天", { route: "箱庭之钥", chapter: "主线剧情 11", day: "第二天（白夜之笼）" }],
  ["白夜之笼/剧情/第一天", { route: "箱庭之钥", chapter: "主线剧情 11", day: "第一天（白夜之笼）" }],
  ["白夜之笼/剧情/最终日", { route: "箱庭之钥", chapter: "主线剧情 11", day: "最终日（白夜之笼）" }],
  ["终结(白夜之笼)/剧情/第一天", { route: "箱庭之钥", chapter: "主线剧情 11", day: "第一天（终结·白夜之笼）" }],
  ["终结(白夜之笼)/剧情/最终日", { route: "箱庭之钥", chapter: "主线剧情 11", day: "最终日（终结·白夜之笼）" }],
  ["神明坠落/剧情/第三天", { route: "箱庭之钥", chapter: "主线剧情 11", day: "第三天（神明坠落）" }],
  ["神明坠落/剧情/第二天", { route: "箱庭之钥", chapter: "主线剧情 11", day: "第二天（神明坠落）" }],
  ["神明坠落/剧情/第一天", { route: "箱庭之钥", chapter: "主线剧情 11", day: "第一天（神明坠落）" }],
  ["神明坠落/剧情/最终日", { route: "箱庭之钥", chapter: "主线剧情 11", day: "最终日（神明坠落）" }],
  ["终结(神明坠落)/剧情/第一天", { route: "箱庭之钥", chapter: "主线剧情 11", day: "第一天（终结·神明坠落）" }],
  ["终结(神明坠落)/剧情/最终日", { route: "箱庭之钥", chapter: "主线剧情 11", day: "最终日（终结·神明坠落）" }],
  // 主线剧情 12：堕天使的挽歌
  ["破碎之日/剧情/第二天", { route: "堕天使的挽歌", chapter: "主线剧情 12", day: "第二天（破碎之日）" }],
  ["破碎之日/剧情/第一天", { route: "堕天使的挽歌", chapter: "主线剧情 12", day: "第一天（破碎之日）" }],
  ["破碎之日/剧情/最终日", { route: "堕天使的挽歌", chapter: "主线剧情 12", day: "最终日（破碎之日）" }],
  ["来自地狱的天使/剧情/第二天", { route: "堕天使的挽歌", chapter: "主线剧情 12", day: "第二天（来自地狱的天使）" }],
  ["来自地狱的天使/剧情/第一天", { route: "堕天使的挽歌", chapter: "主线剧情 12", day: "第一天（来自地狱的天使）" }],
  ["来自地狱的天使/剧情/最终日", { route: "堕天使的挽歌", chapter: "主线剧情 12", day: "最终日（来自地狱的天使）" }],
  ["觐见神明之人（来自地狱的天使）/剧情/第一天", { route: "堕天使的挽歌", chapter: "主线剧情 12", day: "第一天（觐见神明之人·来自地狱的天使）" }],
  ["觐见神明之人（来自地狱的天使）/剧情/最终日", { route: "堕天使的挽歌", chapter: "主线剧情 12", day: "最终日（觐见神明之人·来自地狱的天使）" }],
  ["觐见神明之人（堕天使的挽歌）/剧情/第一天", { route: "堕天使的挽歌", chapter: "主线剧情 12", day: "第一天（觐见神明之人·堕天使的挽歌）" }],
  ["觐见神明之人（堕天使的挽歌）/剧情/最终日", { route: "堕天使的挽歌", chapter: "主线剧情 12", day: "最终日（觐见神明之人·堕天使的挽歌）" }],
  // 主线剧情 13：深渊回声
  ["未竟之愿/剧情/第二天", { route: "深渊回声", chapter: "主线剧情 13", day: "第二天（未竟之愿）" }],
  ["未竟之愿/剧情/第一天", { route: "深渊回声", chapter: "主线剧情 13", day: "第一天（未竟之愿）" }],
  ["未竟之愿/剧情/最终日", { route: "深渊回声", chapter: "主线剧情 13", day: "最终日（未竟之愿）" }],
  ["心之空穴/剧情/最终日1", { route: "深渊回声", chapter: "主线剧情 13", day: "最终日 1（心之空穴）" }],
  ["告罪/剧情/第二天", { route: "深渊回声", chapter: "主线剧情 13", day: "第二天（告罪）" }],
  ["告罪/剧情/第一天", { route: "深渊回声", chapter: "主线剧情 13", day: "第一天（告罪）" }],
  ["告罪/剧情/最终日", { route: "深渊回声", chapter: "主线剧情 13", day: "最终日（告罪）" }],
  ["心之空穴/剧情/最终日2", { route: "深渊回声", chapter: "主线剧情 13", day: "最终日 2（心之空穴）" }],
  // 主线剧情 14：黑匣白花
  ["与你并肩/剧情/第二天", { route: "黑匣白花", chapter: "主线剧情 14", day: "第二天（与你并肩）" }],
  ["与你并肩/剧情/第一天", { route: "黑匣白花", chapter: "主线剧情 14", day: "第一天（与你并肩）" }],
  ["与你并肩/剧情/最终日", { route: "黑匣白花", chapter: "主线剧情 14", day: "最终日（与你并肩）" }],
  ["希望已死/剧情/第二天", { route: "黑匣白花", chapter: "主线剧情 14", day: "第二天（希望已死）" }],
  ["希望已死/剧情/第一天", { route: "黑匣白花", chapter: "主线剧情 14", day: "第一天（希望已死）" }],
  ["希望已死/剧情/最终日", { route: "黑匣白花", chapter: "主线剧情 14", day: "最终日（希望已死）" }],
  ["与你并肩/剧情/特殊灭世", { route: "黑匣白花", chapter: "主线剧情 14", day: "特殊灭世（与你并肩）" }],
  ["希望已死/剧情/特殊灭世", { route: "黑匣白花", chapter: "主线剧情 14", day: "特殊灭世（希望已死）" }],
  // 主线剧情 15：破晓之翼
  ["星辰坠落之时/剧情/第三天", { route: "破晓之翼", chapter: "主线剧情 15", day: "第三天（星辰坠落之时）" }],
  ["星辰坠落之时/剧情/第二天", { route: "破晓之翼", chapter: "主线剧情 15", day: "第二天（星辰坠落之时）" }],
  ["星辰坠落之时/剧情/第一天", { route: "破晓之翼", chapter: "主线剧情 15", day: "第一天（星辰坠落之时）" }],
  ["星辰坠落之时/剧情/最终日", { route: "破晓之翼", chapter: "主线剧情 15", day: "最终日（星辰坠落之时）" }],
  ["最后的战役/剧情/第三天", { route: "破晓之翼", chapter: "主线剧情 15", day: "第三天（最后的战役）" }],
  ["最后的战役/剧情/第二天", { route: "破晓之翼", chapter: "主线剧情 15", day: "第二天（最后的战役）" }],
  ["最后的战役/剧情/第一天", { route: "破晓之翼", chapter: "主线剧情 15", day: "第一天（最后的战役）" }],
  ["最后的战役/剧情/最终日", { route: "破晓之翼", chapter: "主线剧情 15", day: "最终日（最后的战役）" }],
  ["永不磨灭的光芒/剧情/第三天", { route: "破晓之翼", chapter: "主线剧情 15", day: "第三天（永不磨灭的光芒）" }],
  ["永不磨灭的光芒/剧情/第二天", { route: "破晓之翼", chapter: "主线剧情 15", day: "第二天（永不磨灭的光芒）" }],
  ["永不磨灭的光芒/剧情/第一天", { route: "破晓之翼", chapter: "主线剧情 15", day: "第一天（永不磨灭的光芒）" }],
  ["永不磨灭的光芒/剧情/最终日", { route: "破晓之翼", chapter: "主线剧情 15", day: "最终日（永不磨灭的光芒）" }],
  ["终结（破晓之翼）/剧情/第二天", { route: "破晓之翼", chapter: "主线剧情 15", day: "第二天（终结·破晓之翼）" }],
  ["终结（破晓之翼）/剧情/第一天", { route: "破晓之翼", chapter: "主线剧情 15", day: "第一天（终结·破晓之翼）" }],
  ["终结（破晓之翼）/剧情/最终日", { route: "破晓之翼", chapter: "主线剧情 15", day: "最终日（终结·破晓之翼）" }],
  // 主线剧情 16：赤贯的陨星
  ["重生/剧情/最终日", { route: "赤贯的陨星", chapter: "主线剧情 16", day: "最终日（重生）" }],
  ["鏖战/剧情/最终日", { route: "赤贯的陨星", chapter: "主线剧情 16", day: "最终日（鏖战）" }],
  ["最后一杯酒/剧情/第二天", { route: "赤贯的陨星", chapter: "主线剧情 16", day: "第二天（最后一杯酒）" }],
  ["最后一杯酒/剧情/第一天", { route: "赤贯的陨星", chapter: "主线剧情 16", day: "第一天（最后一杯酒）" }],
  ["最后一杯酒/剧情/最终日", { route: "赤贯的陨星", chapter: "主线剧情 16", day: "最终日（最后一杯酒）" }],
  // 主线剧情 17：终焉的命轮
  ["无尽寂地/剧情/第四天", { route: "终焉的命轮", chapter: "主线剧情 17", day: "第四天（无尽寂地）" }],
  ["无尽寂地/剧情/第三天", { route: "终焉的命轮", chapter: "主线剧情 17", day: "第三天（无尽寂地）" }],
  ["无尽寂地/剧情/第二天", { route: "终焉的命轮", chapter: "主线剧情 17", day: "第二天（无尽寂地）" }],
  ["无尽寂地/剧情/第一天", { route: "终焉的命轮", chapter: "主线剧情 17", day: "第一天（无尽寂地）" }],
  ["无尽寂地/剧情/最终日", { route: "终焉的命轮", chapter: "主线剧情 17", day: "最终日（无尽寂地）" }],
  ["复还/剧情/第四天", { route: "终焉的命轮", chapter: "主线剧情 17", day: "第四天（复还）" }],
  ["复还/剧情/第三天", { route: "终焉的命轮", chapter: "主线剧情 17", day: "第三天（复还）" }],
  ["复还/剧情/第二天", { route: "终焉的命轮", chapter: "主线剧情 17", day: "第二天（复还）" }],
  ["复还/剧情/第一天", { route: "终焉的命轮", chapter: "主线剧情 17", day: "第一天（复还）" }],
  ["复还/剧情/最终日", { route: "终焉的命轮", chapter: "主线剧情 17", day: "最终日（复还）" }],
  ["无尽寂地/剧情/特殊灭世", { route: "终焉的命轮", chapter: "主线剧情 17", day: "特殊灭世（无尽寂地）" }],
  ["复还/剧情/特殊灭世", { route: "终焉的命轮", chapter: "主线剧情 17", day: "特殊灭世（复还）" }],
]);

// 已确认章节归属的主线名称集中维护：采集器只写入已有人工作为依据的分类，
// 其余路线继续保留“待人工分类”，避免根据标题自动臆测章节顺序。
const ROUTE_CONTEXTS = new Map([
  ["正轨的箱庭", { chapter: "主线剧情 1" }],
  ["无垢的人偶", { chapter: "主线剧情 2" }],
  ["避世的方舟", { chapter: "主线剧情 3" }],
  ["深渊的步伐", { chapter: "主线剧情 4" }],
  ["飘零的自由者", { chapter: "主线剧情 5" }],
  ["护佑与毁灭的羽翼", { chapter: "主线剧情 6" }],
  ["育种者之章", { chapter: "主线剧情 7" }],
  ["撕裂血月的猎犬", { chapter: "主线剧情 8" }],
  ["庭月棋声", { chapter: "主线剧情 9" }],
  ["般若之怒", { chapter: "主线剧情 10" }],
  ["箱庭之钥", { chapter: "主线剧情 11" }],
  ["堕天使的挽歌", { chapter: "主线剧情 12" }],
  ["深渊回声", { chapter: "主线剧情 13" }],
  ["黑匣白花", { chapter: "主线剧情 14" }],
  ["破晓之翼", { chapter: "主线剧情 15" }],
  ["赤贯的陨星", { chapter: "主线剧情 16" }],
  ["终焉的命轮", { chapter: "主线剧情 17" }],
]);

// 从标准“路线/剧情/阶段”页面名提取元数据，避免把第七天的标签错误复用到后续页面。
function inferStoryOptions(pageTitle) {
  // 个人支线页面统一登记为角色叙事证据，避免被主线章节规则误归类。
  const personalSideStoryMatch = pageTitle.match(/^(.+)\/支线剧情$/u);
  if (personalSideStoryMatch) {
    const character = personalSideStoryMatch[1].trim();
    return {
      storyScope: "character_side_story",
      route: character,
      chapter: `${character}个人支线`,
      day: "完整支线",
      legacyVideoEvidence: [],
      manualStructureNote: "保留页面中的对白、剧情段落与选择树；攻略条件不自动转化为人物事实。",
      manualStructureReference: "支线剧情/神器使",
    };
  }

  // 《飘零的自由者》结局“两个人的城市”各角色专属最终日。
  const twoPersonCityMatch = pageTitle.match(/^(.+)\/两个人的城市$/u);
  if (twoPersonCityMatch) {
    const character = twoPersonCityMatch[1].trim();
    return {
      storyScope: "character_ending",
      route: "飘零的自由者",
      chapter: "主线剧情 5",
      day: `最终日（两个人的城市·${character}）`,
      legacyVideoEvidence: [],
      manualStructureNote: "《飘零的自由者》结局《两个人的城市》中与所选神器使共度最后一天的专属对白。",
      manualStructureReference: "两个人的城市/剧情/最终日",
    };
  }

  const pageContext = PAGE_CONTEXTS.get(pageTitle);
  const marker = "/剧情/";
  const markerIndex = pageTitle.indexOf(marker);
  const route = markerIndex >= 0 ? pageTitle.slice(0, markerIndex) : "";
  const stage = markerIndex >= 0 ? pageTitle.slice(markerIndex + marker.length) : "";
  const routeContext = ROUTE_CONTEXTS.get(route);
  const annotation = loadManualPageAnnotation(pageTitle);

  return {
    storyScope: pageContext || route ? "main_story" : "unclassified",
    route: pageContext?.route || route,
    // 结局别名页优先使用页面级归属；普通页面再使用已确认的主线路线表。
    chapter: pageContext?.chapter || routeContext?.chapter || "待人工分类",
    day: pageContext?.day || stage || "待确认",
    legacyVideoEvidence: ["Bilibili BV17M4y1w7rr：仅保留为既有补充记录，不作为正文主来源"],
    manualStructureNote: annotation.manual_structure_note || "",
    manualStructureReference: annotation.manual_structure_reference || "",
  };
}

async function main() {
  const browser = new BrowserManager({
    // 继续复用已经通过灰机 Wiki 验证的专用会话，不读取个人浏览器资料。
    profileDir: path.resolve(__dirname, "..", ".playwright-profile", "f7d-chrome"),
    artifactDir: path.resolve(__dirname, "..", "artifacts"),
    headless: false,
  });

  try {
    await browser.start();
    await browser.goto(HOME_URL);
    await browser.wait_ready({ timeout: 60_000, settleMs: 1000 });

    const collector = new StoryCollector({
      wikiClient: new WikiClient(browser, { preferWeb: true }),
      storyParser: new StoryParser(),
      outputRoot: path.resolve(__dirname, "..", "..", "..", "knowledge"),
      rawRoot: path.resolve(__dirname, "..", "..", "..", "raw"),
      indexRoot: path.resolve(__dirname, "..", "..", "..", "indexes"),
    });

    for (let i = 0; i < titles.length; i += 1) {
      const title = titles[i];
      try {
        const result = await collector.collect_story_page(title, inferStoryOptions(title));

        console.log("剧情 Wiki 页面采集完成。");
        console.log(`标题：${result.title}`);
        console.log(`章节数量：${result.sectionCount}`);
        console.log(`页面链接数量：${result.linkCount}`);
        console.log(`Raw Markdown：${result.rawMarkdownPath}`);
        console.log(`Clean Markdown：${result.markdownPath}`);
        console.log(`来源索引：${result.sourceIndexPath}`);
        if (batchMode && i < titles.length - 1) {
          await new Promise((resolve) => setTimeout(resolve, 2500));
        }
      } catch (err) {
        if (batchMode && /页面不存在/.test(String(err.message || err))) {
          console.warn(`跳过不存在的页面（红链）：${title}`);
          continue;
        }
        throw err;
      }
    }
  } finally {
    await browser.close();
  }
}

main().catch((error) => {
  console.error("剧情 Wiki 页面采集失败：", error);
  process.exitCode = 1;
});

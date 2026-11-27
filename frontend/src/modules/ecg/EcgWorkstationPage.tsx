import { PlannedModulePage } from "@/components/PlannedModulePage";

export function EcgWorkstationPage() {
  return (
    <PlannedModulePage
      title="ECG 心电图数字化工作站"
      description="目标是从心电图纸质图像或 PDF 中恢复具有物理单位（秒 / mV）的可计算电信号，而不是把 ECG 当普通 OCR。"
      statusLabel="图像流水线尚未实现"
      note="本版本已实现并测试标定、像素到物理量转换、滤波、R 波检测与心率计算等算法原语，但没有实现透视校正、网格检测、导联分割和端到端波形提取。页面不会展示模拟 ECG 波形或伪造的心率。"
      implemented={[
        {
          key: "calibration",
          name: "网格标定模型",
          status: "已实现并测试",
          detail: "根据小格像素、纸速（25/50 mm/s）与增益计算秒/像素、mV/像素及标定置信度；拒绝非法参数。",
        },
        {
          key: "digitize",
          name: "像素轨迹数字化",
          status: "已实现并测试",
          detail: "从二值轨迹掩膜按列取中位像素，转换为时间与 mV；覆盖率不足时明确报错。",
        },
        {
          key: "filters",
          name: "信号处理",
          status: "已实现并测试",
          detail: "零相位带通（默认 0.5–40 Hz）、50 Hz 陷波、基线漂移去除与质量评分。",
        },
        {
          key: "rpeak",
          name: "R 波 / RR / 心率",
          status: "已实现并测试",
          detail: "基于自适应阈值与 promixity 约束的 R 波检测，输出 RR 间期、心率与 SDNN；仅用合成信号验证。",
        },
        {
          key: "contracts",
          name: "ECGRecord 数据契约",
          status: "接口契约",
          detail: "包含导联、采样率、单位、标定、测量值、处理元数据与 provenance；尚未接入 API。",
        },
      ]}
      pending={[
        {
          key: "perspective",
          name: "纸面四角检测与透视校正",
          status: "尚未实现",
          detail: "手机拍摄斜视图像的质量评估与校正；无法可靠确定边界时必须返回质量不足。",
        },
        {
          key: "grid",
          name: "网格检测与坐标标定",
          status: "尚未实现",
          detail: "背景网格识别、大小格像素测量、自动纸速/增益判定与置信度。",
        },
        {
          key: "leads",
          name: "12 导联区域识别",
          status: "尚未实现",
          detail: "导联名称、导联区域与波形区域分割；无法识别的导联必须返回 unknown。",
        },
        {
          key: "extract",
          name: "波形提取与去网格",
          status: "尚未实现",
          detail: "颜色分离、断点处理、伪影识别与导联级轨迹提取。",
        },
        {
          key: "workbench",
          name: "ECG 波形渲染与导出",
          status: "接口契约",
          detail: "12 导联布局、缩放拖动、原始图与波形对照、JSON/CSV/NPZ/WFDB 导出尚未实现。",
        },
      ]}
      plannedSteps={[
        { title: "图像质量评估与纸面校正", description: "倾斜、透视、光照与分辨率检测；失败即返回质量不足状态。" },
        { title: "网格检测与标定", description: "测量小格像素与基线，记录纸速、增益、标定置信度。" },
        { title: "导联识别与波形分割", description: "识别 12 导联标签与区域，逐导联去除网格并提取中心线。" },
        { title: "信号重建与质量检查", description: "像素坐标转换为秒/mV，滤波并输出信号质量与断点信息。" },
        { title: "特征计算与人工复核", description: "R 波、RR、心率计算；结果绑定导联、采样点与算法版本。" },
        { title: "工作站与导出", description: "原图/波形对照、标定调整、人工修订与多格式导出。" },
      ]}
      documentSearchHint="当前可将 ECG 扫描件作为普通文档上传并执行 OCR，以提取报告中的文字与候选字段。该流程不会输出 ECG 波形、R 波或心率，也不会把 OCR 读到的心率当作算法计算结果。"
    />
  );
}

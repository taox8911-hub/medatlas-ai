import { PlannedModulePage } from "@/components/PlannedModulePage";

export function TemperatureWorkstationPage() {
  return (
    <PlannedModulePage
      title="体温单识别工作站"
      description="体温单是独立于普通 OCR 的医学图表识别模块：需要理解坐标系、网格、图例、曲线与日期语义。"
      statusLabel="图表识别尚未实现"
      note="当前仅实现坐标轴两点标定与数据契约。版面识别、图例识别、体温类型判断、曲线提取与跨页合并均未实现；页面不会生成体温点或伪造曲线。"
      implemented={[
        {
          key: "axis",
          name: "坐标轴标定",
          status: "已实现并测试",
          detail: "两点线性标定 pixel↔value，校验像素范围与数值范围，记录方法与置信度。",
        },
        {
          key: "contract",
          name: "体温单结果数据契约",
          status: "接口契约",
          detail: "体温、脉搏、呼吸、血压、疼痛评分点及 unknown 测量类型约束。",
        },
      ]}
      pending={[
        {
          key: "layout",
          name: "版面与网格识别",
          status: "尚未实现",
          detail: "定位图表区域、横纵轴、网格与日期列。",
        },
        {
          key: "legend",
          name: "图例与体温类型识别",
          status: "尚未实现",
          detail: "腋温/口温/肛温等必须依据图例、符号、颜色或文字判断；无法确定时返回 unknown。",
        },
        {
          key: "curves",
          name: "体温/心率/呼吸曲线提取",
          status: "尚未实现",
          detail: "点位检测、颜色分离、曲线连接与坐标到真实数值转换。",
        },
        {
          key: "merge",
          name: "跨页与跨周合并",
          status: "尚未实现",
          detail: "日期对齐、重复点处理与异常点质量提示。",
        },
        {
          key: "review",
          name: "图表人工修订与导出",
          status: "接口契约",
          detail: "原图对照、点位修订与结构化数据导出尚未实现。",
        },
      ]}
      plannedSteps={[
        { title: "图表区域与坐标系检测", description: "识别网格、横纵轴刻度和日期列。" },
        { title: "图例与测量类型识别", description: "关联颜色/符号/文字与腋温、口温、肛温等类型。" },
        { title: "多曲线点位提取", description: "分离体温、脉搏、呼吸等曲线并恢复点位坐标。" },
        { title: "数值与日期换算", description: "通过轴标定转换为真实数值并关联日期/时间。" },
        { title: "跨页合并与人工复核", description: "合并跨页数据，标记异常点，支持人工修订与导出。" },
      ]}
    />
  );
}

import { PlannedModulePage } from "@/components/PlannedModulePage";

export function ImagingWorkstationPage() {
  return (
    <PlannedModulePage
      title="医学影像工作站"
      description="目标是通过 Orthanc 管理 DICOM Study / Series / Instance，集成 OHIF Viewer，并通过 MONAI 运行可追溯的影像推理。"
      statusLabel="浏览器与推理尚未接入"
      note="已实现并测试 DICOM 元数据解析、PHI 替换与完整性检查，以及 Orthanc REST 客户端（Mock 测试）。但尚未提供影像上传 API、OHIF Viewer、MONAI 推理适配器或分割结果可视化；不包含任何模型权重。"
      implemented={[
        {
          key: "dicom",
          name: "DICOM 解析与完整性检查",
          status: "已实现并测试",
          detail: "pydicom 读取 Study/Series/Instance UID、Modality、像素属性；校验必需标签与像素数据长度。",
        },
        {
          key: "anonymize",
          name: "PHI 脱敏辅助",
          status: "已实现并测试",
          detail: "替换患者姓名、ID、出生日期等标签；日志只输出哈希化患者标识。注意：不等于经过验证的 PS3.15 全量脱敏。",
        },
        {
          key: "orthanc",
          name: "Orthanc REST 客户端",
          status: "部分实现",
          detail: "健康检查、上传、Study/Series/Instance 查询与文件获取；服务不可达时抛出明确异常。",
        },
        {
          key: "monai-contract",
          name: "MONAI 推理契约",
          status: "接口契约",
          detail: "模型注册、权重路径与运行时检测；torch/MONAI 缺失或无权重时拒绝推理。",
        },
      ]}
      pending={[
        {
          key: "api",
          name: "影像上传与管理 API",
          status: "尚未实现",
          detail: "Study/Series/Instance 数据模型与 API 尚未接入后端。",
        },
        {
          key: "ohif",
          name: "OHIF Viewer 集成",
          status: "尚未实现",
          detail: "影像浏览、序列切换、窗宽窗位与多切面查看。",
        },
        {
          key: "torch-worker",
          name: "torch-worker 推理镜像",
          status: "尚未实现",
          detail: "PyTorch/MONAI 独立环境与 GPU 推理服务；现有 compose 仅保留占位定义。",
        },
        {
          key: "segmentation",
          name: "真实分割模型与结果可视化",
          status: "尚未实现",
          detail: "没有模型权重和推理代码，因此不会生成分割掩膜或 Dice 指标。",
        },
      ]}
      plannedSteps={[
        { title: "DICOM API 与存储", description: "接入 MinIO/Orthanc，建立影像数据模型并支持脱敏上传。" },
        { title: "影像列表与预览", description: "Study/Series/Instance 列表、缩略图与元数据展示。" },
        { title: "OHIF Viewer", description: "独立影像工作站入口，支持窗宽窗位与序列切换。" },
        { title: "MONAI 推理服务", description: "独立 torch-worker、模型注册、版本管理与推理任务队列。" },
        { title: "结果可视化与复核", description: "分割叠加、Dice/体积等指标、人工复核与导出。" },
      ]}
      documentSearchHint="当前可将 DICOM 导出的影像报告截图作为普通文档进行 OCR；原始 DICOM 文件和影像浏览器尚未接入。"
    />
  );
}

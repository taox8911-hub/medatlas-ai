import {
  CloudServerOutlined,
  FileProtectOutlined,
  SafetyCertificateOutlined,
  ScanOutlined,
} from "@ant-design/icons";
import { Alert, App, Button, Form, Input } from "antd";
import { useEffect, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";

import { authApi } from "@/api/endpoints";
import { getErrorMessage } from "@/api/client";
import { useAuthStore } from "@/stores/auth";

interface LoginValues {
  username: string;
  password: string;
}

export function LoginPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const { message } = App.useApp();
  const { token, setSession } = useAuthStore();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const from = (location.state as { from?: string } | null)?.from ?? "/dashboard";

  useEffect(() => {
    if (token) navigate("/dashboard", { replace: true });
  }, [token, navigate]);

  const onFinish = async (values: LoginValues) => {
    setLoading(true);
    setError(null);
    try {
      const session = await authApi.login(values.username.trim(), values.password);
      setSession(session.access_token, session.user);
      message.success("登录成功");
      navigate(from, { replace: true });
    } catch (caught) {
      setError(getErrorMessage(caught));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="login-shell">
      <section className="login-hero">
        <div>
          <div className="brand" style={{ padding: 0 }}>
            <div className="brand-mark">M</div>
            <div className="brand-text">
              <strong style={{ fontSize: 18 }}>MedAtlas AI</strong>
              <span style={{ color: "#7fb3b0" }}>MEDICAL DOCUMENT INTELLIGENCE</span>
            </div>
          </div>
          <h1>
            从医疗文档到
            <br />
            可复核的结构化数据
          </h1>
          <p>
            医疗文档 OCR、PDF 解析、表格提取与人工复核工作站。
            每个识别结果都保留原图坐标、置信度、引擎版本和来源追溯。
          </p>
          <div className="login-features">
            <div className="login-feature">
              <ScanOutlined style={{ color: "#2dd4bf", marginTop: 2 }} />
              <span>
                <strong>真实 OCR 与 PDF 文本层</strong>
                <br />
                RapidOCR / PP-OCRv4 与 PyMuPDF 文本层，按页记录识别来源。
              </span>
            </div>
            <div className="login-feature">
              <FileProtectOutlined style={{ color: "#2dd4bf", marginTop: 2 }} />
              <span>
                <strong>人工复核不可覆盖原始结果</strong>
                <br />
                修订值单独保存，保留原文、修订人、原因和时间。
              </span>
            </div>
            <div className="login-feature">
              <CloudServerOutlined style={{ color: "#2dd4bf", marginTop: 2 }} />
              <span>
                <strong>GPU / CPU 双模式</strong>
                <br />
                检测真实推理设备，不可用时明确报错，不伪造成功结果。
              </span>
            </div>
          </div>
        </div>
        <div className="login-disclaimer">
          <SafetyCertificateOutlined /> 研究用途平台。AI 输出为辅助结果，必须由具备资质的专业人员复核；
          本系统未经监管许可，不构成临床诊断或医疗器械结论。请勿上传未获授权的患者数据。
        </div>
      </section>

      <section className="login-form-wrap">
        <div className="login-card">
          <h2>登录医疗数据工作站</h2>
          <p className="login-hint">
            使用平台管理员分配的账户登录。首次部署请通过
            <code> scripts/init_database.py --create-admin </code>
            创建管理员，并立即修改初始密码。
          </p>
          {error ? (
            <Alert type="error" showIcon message={error} style={{ marginBottom: 16 }} />
          ) : null}
          <Form<LoginValues> layout="vertical" requiredMark={false} onFinish={onFinish}>
            <Form.Item
              label="用户名"
              name="username"
              rules={[{ required: true, message: "请输入用户名" }]}
            >
              <Input size="large" autoComplete="username" placeholder="username" autoFocus />
            </Form.Item>
            <Form.Item
              label="密码"
              name="password"
              rules={[{ required: true, message: "请输入密码" }]}
            >
              <Input.Password
                size="large"
                autoComplete="current-password"
                placeholder="password"
              />
            </Form.Item>
            <Button type="primary" htmlType="submit" size="large" block loading={loading}>
              登录
            </Button>
          </Form>
          <div className="login-meta">
            <span>MedAtlas AI v0.1.0</span>
            <span>Apache-2.0 · Research use</span>
          </div>
        </div>
      </section>
    </div>
  );
}

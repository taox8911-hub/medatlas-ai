import {
  AppstoreOutlined,
  FileSearchOutlined,
  FileTextOutlined,
  HeartOutlined,
  LogoutOutlined,
  MedicineBoxOutlined,
  SafetyCertificateOutlined,
  SettingOutlined,
  TeamOutlined,
  ThunderboltOutlined,
} from "@ant-design/icons";
import { Button, Dropdown, Layout, Menu, Space, Tag, Tooltip, Grid } from "antd";
import { useMemo, useState } from "react";
import { Outlet, useLocation, useNavigate } from "react-router-dom";

import { authApi } from "@/api/endpoints";
import { StatusTag } from "@/components/StatusTag";
import { useAuthStore } from "@/stores/auth";
import { useUiStore } from "@/stores/ui";

const { Sider, Content } = Layout;

const NAV_ITEMS = [
  {
    type: "group" as const,
    label: "工作区",
    children: [
      { key: "/dashboard", icon: <AppstoreOutlined />, label: "工作台" },
      { key: "/documents", icon: <FileTextOutlined />, label: "文档工作站" },
      { key: "/reviews", icon: <FileSearchOutlined />, label: "复核工作站" },
      { key: "/patients", icon: <TeamOutlined />, label: "患者管理" },
    ],
  },
  {
    type: "group" as const,
    label: "医学分析",
    children: [
      { key: "/ecg", icon: <HeartOutlined />, label: "ECG 工作站" },
      { key: "/temperature", icon: <MedicineBoxOutlined />, label: "体温单工作站" },
      { key: "/imaging", icon: <SafetyCertificateOutlined />, label: "医学影像" },
    ],
  },
  {
    type: "group" as const,
    label: "系统",
    children: [{ key: "/system", icon: <SettingOutlined />, label: "系统状态" }],
  },
];

const TITLES: Record<string, string> = {
  "/dashboard": "工作台",
  "/documents": "文档工作站",
  "/reviews": "复核工作站",
  "/patients": "患者管理",
  "/ecg": "ECG 工作站",
  "/temperature": "体温单工作站",
  "/imaging": "医学影像工作站",
  "/system": "系统状态",
};

export function WorkstationLayout() {
  const navigate = useNavigate();
  const location = useLocation();
  const { user, clear } = useAuthStore();
  const language = useUiStore((state) => state.language);
  const setLanguage = useUiStore((state) => state.setLanguage);
  const [collapsed, setCollapsed] = useState(false);
  const screens = Grid.useBreakpoint();
  const isNarrow = !screens.lg;

  const selectedKey = useMemo(() => {
    if (location.pathname.startsWith("/documents")) return "/documents";
    if (location.pathname.startsWith("/reviews")) return "/reviews";
    if (location.pathname.startsWith("/patients")) return "/patients";
    return location.pathname;
  }, [location.pathname]);

  const title = location.pathname.startsWith("/documents/")
    ? "文档识别与复核"
    : TITLES[location.pathname] ?? "MedAtlas AI";

  const logout = async () => {
    try {
      await authApi.logout();
    } catch {
      // Local token removal is sufficient if the request fails.
    }
    clear();
    navigate("/login", { replace: true });
  };

  return (
    <Layout className="app-shell">
      <Sider
        width={236}
        collapsedWidth={isNarrow ? 0 : 76}
        collapsible
        collapsed={isNarrow ? true : collapsed}
        onCollapse={(value) => setCollapsed(value)}
        breakpoint="lg"
        style={{ background: "var(--sider)", position: isNarrow ? "fixed" : "relative", zIndex: 40, height: "100vh", overflow: "auto" }}
      >
        <div className="brand">
          <div className="brand-mark">M</div>
          <div className="brand-text">
            <strong>MedAtlas AI</strong>
            <span>MEDICAL INTELLIGENCE</span>
          </div>
        </div>
        <Menu
          theme="dark"
          mode="inline"
          selectedKeys={[selectedKey]}
          items={NAV_ITEMS}
          onClick={({ key }) => navigate(key)}
          style={{ background: "transparent", borderInlineEnd: "none", padding: "0 8px" }}
        />
        <div className="sider-footnote">
          <ThunderboltOutlined /> AI 结果为辅助输出，必须人工复核。
          <br />
          不构成临床诊断或医疗器械结论。
        </div>
      </Sider>

      <Layout style={{ minWidth: 0 }}>
        <header className="topbar">
          <div className="topbar-title">
            <h2>{title}</h2>
            <Tag color="orange" style={{ marginInlineEnd: 0 }}>
              AI 辅助 · 需人工复核
            </Tag>
          </div>
          <div className="topbar-actions">
            <Tooltip title="切换界面语言（导航与通用文案）">
              <Button size="small" onClick={() => setLanguage(language === "zh" ? "en" : "zh")}>
                {language === "zh" ? "EN" : "中文"}
              </Button>
            </Tooltip>
            {user ? <StatusTag status={user.role} /> : null}
            <Dropdown
              menu={{
                items: [
                  {
                    key: "profile",
                    label: (
                      <Space direction="vertical" size={0}>
                        <strong>{user?.full_name || user?.username}</strong>
                        <span className="muted" style={{ fontSize: 11 }}>
                          {user?.username}
                        </span>
                      </Space>
                    ),
                    disabled: true,
                  },
                  { type: "divider" },
                  {
                    key: "logout",
                    icon: <LogoutOutlined />,
                    label: "退出登录",
                    onClick: logout,
                  },
                ],
              }}
            >
              <Button type="text">{user?.username ?? "账户"}</Button>
            </Dropdown>
          </div>
        </header>
        <Content>
          <div className="content">
            <Outlet />
          </div>
        </Content>
      </Layout>
    </Layout>
  );
}

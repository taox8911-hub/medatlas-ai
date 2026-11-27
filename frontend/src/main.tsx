import { App as AntdApp, ConfigProvider } from "antd";
import zhCN from "antd/locale/zh_CN";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";

import { AppRoutes } from "@/router";
import "@/styles/global.css";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      refetchOnWindowFocus: false,
      staleTime: 10_000,
    },
  },
});

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <ConfigProvider
      locale={zhCN}
      theme={{
        token: {
          colorPrimary: "#0d9488",
          colorInfo: "#0d9488",
          borderRadius: 8,
          fontFamily:
            '"Inter", "PingFang SC", "Microsoft YaHei", "Segoe UI", system-ui, sans-serif',
          colorText: "#0f172a",
          colorTextSecondary: "#64748b",
          colorBorderSecondary: "#e2e8f0",
        },
        components: {
          Layout: {
            siderBg: "#0b1f24",
            headerBg: "#ffffff",
          },
          Menu: {
            darkItemBg: "transparent",
            darkItemSelectedBg: "#115e59",
            darkItemHoverBg: "#123039",
            darkGroupTitleColor: "#5f818a",
          },
          Table: {
            headerBg: "#f8fafc",
            headerColor: "#475569",
          },
        },
      }}
    >
      <AntdApp>
        <QueryClientProvider client={queryClient}>
          <BrowserRouter>
            <AppRoutes />
          </BrowserRouter>
        </QueryClientProvider>
      </AntdApp>
    </ConfigProvider>
  </StrictMode>,
);

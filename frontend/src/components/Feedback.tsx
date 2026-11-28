import { Alert, Spin } from "antd";

export function LoadingBlock({ tip = "加载中…" }: { tip?: string }) {
  return (
    <div style={{ display: "grid", placeItems: "center", minHeight: 240 }}>
      <Spin description={tip} size="large">
        <div style={{ width: 1, height: 1 }} />
      </Spin>
    </div>
  );
}

export function ErrorBlock({ message }: { message: string }) {
  return <Alert type="error" showIcon title="加载失败" description={message} />;
}

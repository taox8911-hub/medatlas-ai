import { PlusOutlined, TeamOutlined } from "@ant-design/icons";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { App, Button, DatePicker, Form, Input, Modal, Select, Table, Tag } from "antd";
import type { ColumnsType } from "antd/es/table";
import dayjs, { type Dayjs } from "dayjs";
import { useState } from "react";

import { getErrorMessage } from "@/api/client";
import { patientApi } from "@/api/endpoints";
import { ErrorBlock, LoadingBlock } from "@/components/Feedback";
import { PageHeader } from "@/components/PageHeader";
import { useAuthStore } from "@/stores/auth";
import type { Patient } from "@/types";

interface PatientFormValues {
  patient_code: string;
  name?: string;
  gender?: string;
  birth_date?: Dayjs | null;
  note?: string;
}

export function PatientsPage() {
  const { message } = App.useApp();
  const queryClient = useQueryClient();
  const user = useAuthStore((state) => state.user);
  const canWrite = user?.role === "admin" || user?.role === "researcher";
  const [open, setOpen] = useState(false);
  const [form] = Form.useForm<PatientFormValues>();

  const patientsQuery = useQuery({ queryKey: ["patients"], queryFn: patientApi.list });

  const createMutation = useMutation({
    mutationFn: (values: PatientFormValues) =>
      patientApi.create({
        patient_code: values.patient_code,
        name: values.name,
        gender: values.gender,
        birth_date: values.birth_date ? values.birth_date.format("YYYY-MM-DD") : null,
        note: values.note,
      }),
    onSuccess: () => {
      message.success("患者档案已创建");
      setOpen(false);
      form.resetFields();
      void queryClient.invalidateQueries({ queryKey: ["patients"] });
    },
    onError: (error) => message.error(getErrorMessage(error)),
  });

  const columns: ColumnsType<Patient> = [
    {
      title: "患者编号",
      dataIndex: "patient_code",
      render: (value: string) => (
        <span>
          <TeamOutlined style={{ color: "#0d9488", marginRight: 6 }} />
          <strong>{value}</strong>
        </span>
      ),
    },
    {
      title: "姓名",
      dataIndex: "name",
      render: (value: string | null) => value ?? <span className="muted">未填写</span>,
    },
    { title: "性别", dataIndex: "gender", width: 80 },
    {
      title: "出生日期",
      dataIndex: "birth_date",
      width: 120,
      render: (value: string | null) => value ?? "—",
    },
    {
      title: "备注",
      dataIndex: "note",
      ellipsis: true,
      render: (value: string | null) => value ?? "—",
    },
    {
      title: "创建时间",
      dataIndex: "created_at",
      width: 160,
      render: (value: string) => (
        <span className="mono muted">{dayjs(value).format("YYYY-MM-DD HH:mm")}</span>
      ),
    },
  ];

  return (
    <>
      <PageHeader
        title="患者管理"
        description="使用伪匿名患者编号关联文档。姓名与出生日期属于敏感字段，请遵循所在机构的数据治理要求。"
        actions={
          canWrite ? (
            <Button type="primary" icon={<PlusOutlined />} onClick={() => setOpen(true)}>
              新建患者档案
            </Button>
          ) : (
            <Tag>当前角色只读</Tag>
          )
        }
      />
      <div className="panel">
        {patientsQuery.isLoading ? (
          <LoadingBlock />
        ) : patientsQuery.isError ? (
          <ErrorBlock message={getErrorMessage(patientsQuery.error)} />
        ) : (
          <Table<Patient>
            rowKey="id"
            columns={columns}
            dataSource={patientsQuery.data ?? []}
            locale={{ emptyText: "暂无患者档案" }}
            pagination={{ pageSize: 15, showSizeChanger: false }}
            scroll={{ x: 800 }}
          />
        )}
      </div>

      <Modal
        open={open}
        title="新建患者档案"
        okText="创建"
        cancelText="取消"
        confirmLoading={createMutation.isPending}
        onCancel={() => setOpen(false)}
        onOk={() => form.submit()}
      >
        <Form<PatientFormValues>
          form={form}
          layout="vertical"
          onFinish={(values) => createMutation.mutate(values)}
        >
          <Form.Item
            name="patient_code"
            label="患者编号（伪匿名）"
            rules={[{ required: true, message: "请输入患者编号" }]}
          >
            <Input placeholder="例如 STUDY-0001" />
          </Form.Item>
          <Form.Item name="name" label="姓名（可选）">
            <Input placeholder="仅在获授权时填写" />
          </Form.Item>
          <Form.Item name="gender" label="性别">
            <Select
              allowClear
              options={[
                { value: "male", label: "男" },
                { value: "female", label: "女" },
                { value: "other", label: "其他" },
              ]}
            />
          </Form.Item>
          <Form.Item name="birth_date" label="出生日期">
            <DatePicker style={{ width: "100%" }} />
          </Form.Item>
          <Form.Item name="note" label="备注">
            <Input.TextArea autoSize={{ minRows: 2 }} />
          </Form.Item>
        </Form>
      </Modal>
    </>
  );
}

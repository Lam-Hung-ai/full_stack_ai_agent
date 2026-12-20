// @vitest-environment jsdom

import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Interaction } from "../utils/interactions";
import { InteractionCard } from "./interaction-card";

afterEach(cleanup);

const asked: Interaction = {
  action_id: "a",
  interrupt_id: "i",
  kind: "user_question",
  status: "waiting",
  questions: [
    {
      question: "Vị trí nào?",
      header: "Vị trí",
      options: [
        { label: "Kế toán", description: "Phòng Tài chính" },
        { label: "Nhân sự" },
      ],
      multi_select: false,
    },
    {
      question: "Gửi qua kênh nào?",
      header: "Kênh",
      options: [{ label: "Email" }, { label: "Zalo" }],
      multi_select: true,
    },
    { question: "Tên ứng viên?", options: [], multi_select: false },
  ],
};

describe("InteractionCard", () => {
  it("leaves a waiting question to the panel below, where it is asked and answered", () => {
    render(<InteractionCard interaction={asked} onAnswer={vi.fn()} />);

    // Shown once on screen: the panel holds the question while it waits.
    expect(screen.queryByText("Vị trí nào?")).toBeNull();
    expect(screen.getByText("Đang chờ bạn trả lời ở khung bên dưới.")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Gửi trả lời" })).toBeNull();
    expect(screen.queryByLabelText("Kế toán")).toBeNull();
  });

  it("shows each question with the answer given once answered", () => {
    render(
      <InteractionCard
        interaction={{
          ...asked,
          status: "answered",
          response: {
            answers: [
              { selected: ["Kế toán"], text: "" },
              { selected: ["Email", "Zalo"], text: "SMS" },
              { selected: [], text: "An" },
            ],
          },
        }}
      />,
    );

    expect(screen.getByText("Kế toán")).toBeTruthy();
    expect(screen.getByText("Email, Zalo, SMS")).toBeTruthy();
    expect(screen.getByText("An")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Gửi trả lời" })).toBeNull();
  });

  it("shows a question saved before options as it was", () => {
    render(
      <InteractionCard
        interaction={{
          action_id: "a",
          interrupt_id: "i",
          kind: "user_question",
          status: "answered",
          question: "Phòng nào?",
          response: "Phòng A",
        }}
      />,
    );

    expect(screen.getByText("Phòng nào?")).toBeTruthy();
    expect(screen.getByText("Phòng A")).toBeTruthy();
  });

  it("allows or refuses a tool in the card", () => {
    const onAnswer = vi.fn();
    render(
      <InteractionCard
        interaction={{ action_id: "a", interrupt_id: "t", kind: "tool_approval", status: "waiting", tool_name: "create_file" }}
        onAnswer={onAnswer}
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: "Từ chối" }));

    expect(onAnswer).toHaveBeenCalledWith({ approved: false });
  });

  it("reads a waiting question this tab cannot answer", () => {
    render(<InteractionCard interaction={asked} />);

    expect(screen.getByText("Vị trí nào?")).toBeTruthy();
  });

  it("leaves another member's pause to its sender", () => {
    render(<InteractionCard answeredByOther interaction={asked} />);

    expect(screen.getByText("Vị trí nào?")).toBeTruthy();
    expect(screen.getByText("Chỉ người gửi lượt này mới trả lời được.")).toBeTruthy();
    expect(screen.queryByText("Đang chờ bạn trả lời ở khung bên dưới.")).toBeNull();
  });

  it("offers no tool approval on another member's turn", () => {
    render(
      <InteractionCard
        answeredByOther
        interaction={{ action_id: "a", interrupt_id: "t", kind: "tool_approval", status: "waiting", tool_name: "create_file" }}
      />,
    );

    expect(screen.queryByRole("button", { name: "Cho phép" })).toBeNull();
    expect(screen.getByText("Chỉ người gửi lượt này mới trả lời được.")).toBeTruthy();
  });
});

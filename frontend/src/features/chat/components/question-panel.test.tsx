// @vitest-environment jsdom

import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Interaction } from "../utils/interactions";
import { QuestionPanel } from "./question-panel";

// jsdom không có ResizeObserver mà ô chọn nhiều đáp án (Radix) dùng.
beforeEach(() => {
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    },
  );
});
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
      options: [{ label: "Kế toán", description: "Phòng Tài chính" }, { label: "Nhân sự" }],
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

async function next() {
  fireEvent.click(screen.getByRole("button", { name: /Tiếp/ }));
}

describe("QuestionPanel", () => {
  it("shows one question at a time and sends once the last is answered", async () => {
    const onAnswer = vi.fn();
    render(<QuestionPanel interaction={asked} onAnswer={onAnswer} />);

    expect(screen.getByText("Câu 1/3")).toBeTruthy();
    expect(screen.getByText("Vị trí nào?")).toBeTruthy();
    expect(screen.queryByText("Gửi qua kênh nào?")).toBeNull();
    expect(screen.getByText("Phòng Tài chính")).toBeTruthy();
    fireEvent.click(screen.getByLabelText("Kế toán"));
    await next();

    await waitFor(() => expect(screen.getByText("Gửi qua kênh nào?")).toBeTruthy());
    expect(screen.getByText("Câu 2/3")).toBeTruthy();
    fireEvent.click(screen.getByLabelText("Email"));
    fireEvent.click(screen.getByLabelText("Zalo"));
    await next();

    await waitFor(() => expect(screen.getByText("Tên ứng viên?")).toBeTruthy());
    expect(screen.queryByRole("button", { name: /Tiếp/ })).toBeNull();
    fireEvent.change(screen.getByPlaceholderText("Nhập câu trả lời…"), { target: { value: " An " } });
    fireEvent.click(screen.getByRole("button", { name: "Gửi trả lời" }));

    await waitFor(() => expect(onAnswer).toHaveBeenCalledTimes(1));
    expect(onAnswer).toHaveBeenCalledWith({
      answers: [
        { selected: ["Kế toán"], text: undefined },
        { selected: ["Email", "Zalo"], text: undefined },
        { selected: [], text: "An" },
      ],
    });
  });

  it("marks the recommended option and answers with its plain label", async () => {
    const onAnswer = vi.fn();
    const question: Interaction = {
      ...asked,
      questions: [
        {
          question: "Ngôn ngữ nào?",
          options: [{ label: "Python", recommended: true }, { label: "Go" }],
          multi_select: false,
        },
      ],
    };
    render(<QuestionPanel interaction={question} onAnswer={onAnswer} />);

    expect(screen.getAllByText("Đề xuất")).toHaveLength(1);
    fireEvent.click(screen.getByLabelText("Python"));
    fireEvent.click(screen.getByRole("button", { name: /Gửi trả lời/ }));

    await waitFor(() =>
      expect(onAnswer).toHaveBeenCalledWith({ answers: [{ selected: ["Python"], text: undefined }] }),
    );
  });

  it("does not go on while the question has no answer", async () => {
    render(<QuestionPanel interaction={asked} onAnswer={vi.fn()} />);

    await next();

    await waitFor(() => expect(screen.getByText("Chọn một đáp án hoặc nhập câu trả lời")).toBeTruthy());
    expect(screen.getByText("Câu 1/3")).toBeTruthy();
  });

  it("keeps the answers when going back", async () => {
    render(<QuestionPanel interaction={asked} onAnswer={vi.fn()} />);
    fireEvent.click(screen.getByLabelText("Nhân sự"));
    await next();
    await waitFor(() => expect(screen.getByText("Câu 2/3")).toBeTruthy());

    fireEvent.click(screen.getByRole("button", { name: /Quay lại/ }));

    await waitFor(() => expect((screen.getByLabelText("Nhân sự") as HTMLInputElement).checked).toBe(true));
  });

  it("types another answer in place of a single pick with Khác", async () => {
    const onAnswer = vi.fn();
    render(<QuestionPanel interaction={{ ...asked, questions: [asked.questions![0]] }} onAnswer={onAnswer} />);

    fireEvent.click(screen.getByLabelText("Kế toán"));
    fireEvent.click(screen.getByLabelText("Khác"));
    fireEvent.change(screen.getByPlaceholderText("Nhập câu trả lời…"), { target: { value: "Kiểm toán" } });
    fireEvent.click(screen.getByRole("button", { name: "Gửi trả lời" }));

    await waitFor(() => expect(onAnswer).toHaveBeenCalled());
    expect(onAnswer).toHaveBeenCalledWith({ answers: [{ selected: [], text: "Kiểm toán" }] });
  });

  it("lets the user skip the questions on the first step", () => {
    const onSkip = vi.fn();
    render(<QuestionPanel interaction={asked} onAnswer={vi.fn()} onSkip={onSkip} />);

    fireEvent.click(screen.getByRole("button", { name: "Bỏ qua" }));

    expect(onSkip).toHaveBeenCalled();
  });
});

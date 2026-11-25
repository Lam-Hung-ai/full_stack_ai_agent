import { z } from "zod";

// Mirrors the backend limits for a friendlier message; FastAPI stays the authority.
export const questionSchema = z.object({
  text: z.string().trim().min(1, "Nhập câu hỏi").max(32_000, "Câu hỏi quá dài"),
});

type AnswerDraft = { selected: string[]; other: boolean; text: string };

/**
 * Why a question is not answered yet, with the field to show it on: a pick, or
 * typed text when the user chose "Khác" or the question has no options.
 */
export function missingAnswer(
  answer: AnswerDraft,
  hasOptions: boolean,
): { field: "selected" | "text"; message: string } | null {
  const typed = (answer.other || !hasOptions) && answer.text.trim() !== "";
  if (answer.selected.length > 0 || typed) return null;
  return hasOptions
    ? { field: "selected", message: "Chọn một đáp án hoặc nhập câu trả lời" }
    : { field: "text", message: "Nhập câu trả lời" };
}

/**
 * The answers to the questions of one `ask_user` card, in the questions' order.
 * `other` is the card's "Khác" choice: the typed text counts then. A question
 * without options is answered with text only.
 */
export function answersSchema(questions: readonly { options: readonly unknown[] }[]) {
  return z.object({
    answers: z
      .array(
        z.object({
          selected: z.array(z.string()),
          other: z.boolean(),
          text: z.string().max(4_000, "Câu trả lời quá dài"),
        }),
      )
      .superRefine((answers, ctx) => {
        answers.forEach((answer, index) => {
          const missing = missingAnswer(answer, (questions[index]?.options.length ?? 0) > 0);
          if (missing) ctx.addIssue({ code: "custom", path: [index, missing.field], message: missing.message });
        });
      }),
  });
}

export type AnswerValues = z.infer<ReturnType<typeof answersSchema>>;
export type QuestionValues = z.infer<typeof questionSchema>;

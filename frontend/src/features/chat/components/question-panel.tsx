"use client";

import { useMemo, useState } from "react";
import { Controller, useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { ArrowLeftIcon, ArrowRightIcon, CheckIcon } from "lucide-react";
import { Button } from "@/components/ui/button";
import { answersSchema, missingAnswer, type AnswerValues } from "../schemas/chat.schema";
import { type Interaction, type InteractionAnswer, questionsOf } from "../utils/interactions";
import { ChoiceList, QuestionTitle } from "./question-fields";

/**
 * Where the user answers the agent's questions: it takes the composer's place
 * while the agent waits, and shows one question at a time. "Tiếp" moves on once
 * the question has an answer; only the last step sends them all. "Bỏ qua" stops
 * the turn, so the user can ask something else.
 */
export function QuestionPanel({
  interaction,
  onAnswer,
  onSkip,
}: {
  interaction: Interaction;
  onAnswer: (answer: InteractionAnswer) => void;
  onSkip?: () => void;
}) {
  const questions = useMemo(() => questionsOf(interaction), [interaction]);
  const schema = useMemo(() => answersSchema(questions), [questions]);
  const [step, setStep] = useState(0);
  const form = useForm<AnswerValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      answers: questions.map(() => ({ selected: [], other: false, text: "" })),
    },
  });
  const { errors } = form.formState;
  const item = questions[step];
  if (!item) return null;
  const last = step === questions.length - 1;

  const send = form.handleSubmit((values) =>
    onAnswer({
      answers: values.answers.map((answer, index) => {
        const typed = answer.other || questions[index].options.length === 0;
        return { selected: answer.selected, text: typed ? answer.text.trim() : undefined };
      }),
    }),
  );
  // One question must be answered before the next; the others are checked on send.
  const next = () => {
    const missing = missingAnswer(form.getValues(`answers.${step}`), item.options.length > 0);
    if (missing) form.setError(`answers.${step}.${missing.field}`, { message: missing.message });
    else setStep(step + 1);
  };

  return (
    <form
      aria-label="Trả lời câu hỏi của agent"
      className="flex flex-col gap-3 rounded-2xl border bg-background p-3 shadow-xs"
      noValidate
      onSubmit={(event) => {
        event.preventDefault();
        if (last) void send();
        else next();
      }}
    >
      <QuestionTitle item={item} />
      <div className="pl-6">
        <Controller
          control={form.control}
          key={step}
          name={`answers.${step}`}
          render={({ field }) => (
            <ChoiceList
              error={errors.answers?.[step]?.selected?.message ?? errors.answers?.[step]?.text?.message}
              id={`question-${step}`}
              item={item}
              onChange={(value) => {
                form.clearErrors(`answers.${step}`);
                field.onChange(value);
              }}
              value={field.value}
            />
          )}
        />
      </div>
      <div className="flex items-center justify-between gap-2">
        <span className="text-muted-foreground text-xs">
          Câu {step + 1}/{questions.length}
        </span>
        <div className="flex gap-2">
          {onSkip && step === 0 && (
            <Button onClick={onSkip} size="sm" type="button" variant="ghost">
              Bỏ qua
            </Button>
          )}
          {step > 0 && (
            <Button onClick={() => setStep(step - 1)} size="sm" type="button" variant="outline">
              <ArrowLeftIcon />
              Quay lại
            </Button>
          )}
          <Button size="sm" type="submit">
            {last ? (
              <>
                <CheckIcon />
                Gửi trả lời
              </>
            ) : (
              <>
                Tiếp
                <ArrowRightIcon />
              </>
            )}
          </Button>
        </div>
      </div>
    </form>
  );
}

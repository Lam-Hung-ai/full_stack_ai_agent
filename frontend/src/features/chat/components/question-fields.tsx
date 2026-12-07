"use client";

import { MessageCircleQuestionIcon } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Checkbox } from "@/components/ui/checkbox";
import { Field, FieldError, FieldLabel } from "@/components/ui/field";
import { Textarea } from "@/components/ui/textarea";
import type { AnswerValues } from "../schemas/chat.schema";
import type { InteractionQuestion } from "../utils/interactions";

/** What the user has chosen and typed for one question, as the form holds it. */
export type Choice = AnswerValues["answers"][number];

export function QuestionTitle({ item }: { item: InteractionQuestion }) {
  return (
    <p className="flex items-start gap-2 font-medium">
      <MessageCircleQuestionIcon className="mt-0.5 size-4 shrink-0 text-muted-foreground" />
      <span className="flex flex-col items-start gap-1">
        {item.header && <Badge variant="secondary">{item.header}</Badge>}
        {/* The agent speaking: the answers' serif. */}
        <span className="font-normal font-serif text-base">{item.question}</span>
      </span>
    </p>
  );
}

export function ChoiceList({
  id,
  item,
  value,
  onChange,
  error,
}: {
  id: string;
  item: InteractionQuestion;
  value: Choice;
  onChange: (value: Choice) => void;
  error?: string;
}) {
  const hasOptions = item.options.length > 0;
  const toggle = (label: string) => {
    if (!item.multi_select) return onChange({ ...value, selected: [label], other: false });
    const selected = value.selected.includes(label)
      ? value.selected.filter((picked) => picked !== label)
      : [...value.selected, label];
    onChange({ ...value, selected });
  };
  const toggleOther = () =>
    onChange(
      item.multi_select
        ? { ...value, other: !value.other }
        : { ...value, selected: [], other: true },
    );
  const row = "flex cursor-pointer items-start gap-2 rounded-md border bg-background p-2 has-[:checked]:border-primary";
  const mark = (checked: boolean, change: () => void, label: string) =>
    item.multi_select ? (
      <Checkbox aria-label={label} checked={checked} className="mt-0.5" onCheckedChange={change} />
    ) : (
      <input
        aria-label={label}
        checked={checked}
        className="mt-1 accent-primary"
        name={id}
        onChange={change}
        type="radio"
      />
    );
  return (
    <Field data-invalid={!!error && !hasOptions}>
      {hasOptions && (
        <div className="flex flex-col gap-1.5" role={item.multi_select ? "group" : "radiogroup"}>
          {item.options.map((option) => (
            <label className={row} key={option.label}>
              {mark(value.selected.includes(option.label), () => toggle(option.label), option.label)}
              <span className="flex flex-col">
                <span className="flex items-center gap-2 font-medium">
                  {option.label}
                  {option.recommended && <Badge variant="secondary">Đề xuất</Badge>}
                </span>
                {option.description && (
                  <span className="text-muted-foreground text-xs">{option.description}</span>
                )}
              </span>
            </label>
          ))}
          <label className={row}>
            {mark(value.other, toggleOther, "Khác")}
            <span className="font-medium">Khác</span>
          </label>
        </div>
      )}
      {(value.other || !hasOptions) && (
        <>
          <FieldLabel className="sr-only" htmlFor={`${id}-text`}>
            Câu trả lời
          </FieldLabel>
          <Textarea
            aria-invalid={!!error}
            id={`${id}-text`}
            onChange={(event) => onChange({ ...value, text: event.target.value })}
            placeholder="Nhập câu trả lời…"
            value={value.text}
          />
        </>
      )}
      {error && <FieldError errors={[{ message: error }]} />}
    </Field>
  );
}

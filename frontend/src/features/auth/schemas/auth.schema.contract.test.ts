import { describe, expect, it } from "vitest";
import {
  AuthenticationConfirmPasswordResetBody,
  AuthenticationRegisterBody,
  authenticationConfirmPasswordResetBodyPasswordMax,
  authenticationConfirmPasswordResetBodyPasswordMin,
  authenticationRegisterBodyNameMax,
  authenticationRegisterBodyPasswordMax,
  authenticationRegisterBodyPasswordMin,
} from "@/generated/api/zod/authentication/authentication";
import { newPasswordSchema, registerSchema } from "./auth.schema";

/**
 * The forms keep their own Zod schemas for the Vietnamese messages and the
 * extra password rules; the backend stays the authority. These tests tie the
 * numbers in them to the request schemas generated from the OpenAPI document,
 * so a limit changed in the backend fails here after `pnpm generate:api`
 * instead of showing up as a rejected form in production.
 */

/** Meets every complexity rule of the form, at exactly `length` characters. */
const strong = (length: number) => `Aa1!${"x".repeat(length - 4)}`;

describe("register form and its generated request body", () => {
  const email = "an@example.com";

  it("accept and refuse the same name lengths", () => {
    const lengths = [1, authenticationRegisterBodyNameMax, authenticationRegisterBodyNameMax + 1];
    for (const length of lengths) {
      const input = { name: "n".repeat(length), email, password: strong(12) };
      expect(registerSchema.safeParse(input).success, `name of ${length}`).toBe(
        AuthenticationRegisterBody.safeParse(input).success,
      );
    }
  });

  it("accept and refuse the same password lengths", () => {
    const lengths = [
      authenticationRegisterBodyPasswordMin - 1,
      authenticationRegisterBodyPasswordMin,
      authenticationRegisterBodyPasswordMax,
      authenticationRegisterBodyPasswordMax + 1,
    ];
    for (const length of lengths) {
      const input = { name: "An", email, password: strong(length) };
      expect(registerSchema.safeParse(input).success, `password of ${length}`).toBe(
        AuthenticationRegisterBody.safeParse(input).success,
      );
    }
  });

  it("produce a body the generated schema accepts", () => {
    const form = registerSchema.parse({ name: " An ", email, password: strong(12) });
    expect(AuthenticationRegisterBody.safeParse(form).success).toBe(true);
  });
});

describe("new password form and its generated request body", () => {
  it("accept and refuse the same password lengths", () => {
    const lengths = [
      authenticationConfirmPasswordResetBodyPasswordMin - 1,
      authenticationConfirmPasswordResetBodyPasswordMin,
      authenticationConfirmPasswordResetBodyPasswordMax,
      authenticationConfirmPasswordResetBodyPasswordMax + 1,
    ];
    for (const length of lengths) {
      const password = strong(length);
      expect(newPasswordSchema.safeParse({ password, confirm: password }).success, `${length}`).toBe(
        AuthenticationConfirmPasswordResetBody.safeParse({ password, token: "t" }).success,
      );
    }
  });
});

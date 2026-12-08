import {
  authenticationConfirmEmail,
  authenticationConfirmPasswordReset,
  authenticationLogin,
  authenticationLogout,
  authenticationRegister,
  authenticationRequestEmailVerification,
  authenticationRequestPasswordReset,
  authenticationStartSession,
} from "@/generated/api/hooks/authentication/authentication";
import type { LoginInput, PasswordResetInput, RegisterInput } from "../types/auth.types";

export function login(input: LoginInput) {
  return authenticationLogin(input);
}

export function register(input: RegisterInput) {
  return authenticationRegister(input);
}

/** Rotate the refresh cookie and load the user in one round trip. */
export function startSession() {
  return authenticationStartSession();
}

export function logout() {
  return authenticationLogout();
}

/** 202 whether or not the email has an account. */
export function requestPasswordReset(email: string) {
  return authenticationRequestPasswordReset({ email }).then(() => undefined);
}

export function confirmPasswordReset(input: PasswordResetInput) {
  return authenticationConfirmPasswordReset(input);
}

/** 202 whether or not the email has an unverified account. */
export function requestEmailVerification(email: string) {
  return authenticationRequestEmailVerification({ email }).then(() => undefined);
}

export function confirmEmail(token: string) {
  return authenticationConfirmEmail({ token });
}

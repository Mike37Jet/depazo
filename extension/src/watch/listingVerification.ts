import * as z from "zod/mini";
import { LISTING_STATUSES, listingIdInUrl } from "../sources/plusvalia/readPlusvaliaListingPage";
import {
  DELIVERY_ERROR_CODES,
  exchangeNativeMessage,
  type NativeHostConnection,
} from "./nativeDelivery";

export const VERIFICATION_FORMAT = "depazo.verification";
export const VERIFICATION_FORMAT_VERSION = 1;
export const VERIFICATIONS_PER_CYCLE = 3;
export const MAX_QUEUED_VERIFICATIONS = 5;
export const MAX_KEPT_RESULTS = 20;

const count = z.int().check(z.nonnegative());

export const listingExternalIdSchema = z.string().check(z.regex(/^\d{1,20}$/));

export const verificationTargetSchema = z
  .strictObject({ externalId: listingExternalIdSchema, url: z.string().check(z.maxLength(2048)) })
  .check(z.refine((target) => listingIdInUrl(target.url) === target.externalId));

export const verificationResultSchema = z.strictObject({
  externalId: listingExternalIdSchema,
  status: z.enum(LISTING_STATUSES),
});

export type VerificationTarget = z.infer<typeof verificationTargetSchema>;
export type VerificationResult = z.infer<typeof verificationResultSchema>;

export interface VerificationRequest {
  format: typeof VERIFICATION_FORMAT;
  version: typeof VERIFICATION_FORMAT_VERSION;
  results: VerificationResult[];
  limit: number;
}

export type VerificationOutcome =
  | { kind: "answered"; due: VerificationTarget[] }
  | { kind: "failed" };

const verificationReplySchema = z.union([
  z.strictObject({
    ok: z.literal(true),
    retired: count,
    confirmed: count,
    due: z.array(verificationTargetSchema).check(z.maxLength(MAX_QUEUED_VERIFICATIONS)),
  }),
  z.strictObject({ ok: z.literal(false), error: z.enum(DELIVERY_ERROR_CODES) }),
]);

const FAILED: VerificationOutcome = { kind: "failed" };

export function buildVerificationRequest(
  results: readonly VerificationResult[],
  limit: number,
): VerificationRequest {
  return {
    format: VERIFICATION_FORMAT,
    version: VERIFICATION_FORMAT_VERSION,
    results: results.slice(-MAX_KEPT_RESULTS),
    limit,
  };
}

export function verificationOutcomeFrom(reply: unknown): VerificationOutcome {
  const parsed = verificationReplySchema.safeParse(reply);
  if (!parsed.success || !parsed.data.ok) {
    return FAILED;
  }
  return { kind: "answered", due: parsed.data.due };
}

export async function exchangeVerification(
  connection: NativeHostConnection,
  request: VerificationRequest,
): Promise<VerificationOutcome> {
  const exchange = await exchangeNativeMessage(connection, request);
  return exchange.kind === "replied" ? verificationOutcomeFrom(exchange.reply) : FAILED;
}

export function withoutSentResults(
  kept: readonly VerificationResult[],
  sent: readonly VerificationResult[],
): VerificationResult[] {
  return kept.filter(
    (result) =>
      !sent.some(
        (delivered) =>
          delivered.externalId === result.externalId && delivered.status === result.status,
      ),
  );
}

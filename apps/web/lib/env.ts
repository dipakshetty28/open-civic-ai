export const env = {
  appEnv: process.env.APP_ENV ?? "local",
  apiBaseUrl: process.env.API_BASE_URL ?? "http://localhost:8000",
  cognitoDomain: process.env.COGNITO_DOMAIN,
  cognitoClientId: process.env.COGNITO_CLIENT_ID,
  cognitoRedirectUri: process.env.COGNITO_REDIRECT_URI ?? "http://localhost:3000/api/auth/callback",
  cognitoLogoutUri: process.env.COGNITO_LOGOUT_URI ?? "http://localhost:3000",
  devToken: process.env.OPEN_CIVIC_DEV_TOKEN ?? "dev-admin"
} as const;

export function requireOidcConfig() {
  if (!env.cognitoDomain || !env.cognitoClientId) throw new Error("Cognito web configuration is incomplete");
  return { domain: env.cognitoDomain.replace(/\/$/, ""), clientId: env.cognitoClientId };
}

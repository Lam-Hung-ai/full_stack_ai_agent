/**
 * The access-token cookie the backend sets (`app.infrastructure.http.authentication`).
 * Its name is shared with the server side of Next, which can see that a
 * session exists without ever reading the token.
 */
export const ACCESS_COOKIE = "access_token";

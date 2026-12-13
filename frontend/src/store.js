import { createContext, useContext } from "react";

export const Store = createContext(null);
export const useStore = () => useContext(Store);

const currency = new Intl.NumberFormat("en-NG", {
  style: "currency", currency: "NGN", minimumFractionDigits: 0, maximumFractionDigits: 2,
});
export const money = amount => currency.format(amount);
export const displayDate = value => new Intl.DateTimeFormat("en-NG", {
  dateStyle: "medium", timeStyle: "short", timeZone: "Africa/Lagos",
}).format(new Date(value));
export const orderUrl = reference => "/orders/" + reference + "/";
export const productUrl = slug => "/products/" + encodeURIComponent(slug) + "/";

let accessToken;
let pendingRefresh;

async function authRequest(action, body = {}, csrf) {
  const cookie = document.cookie.split("; ").find(value => value.startsWith("csrftoken="));
  return fetch("/api/auth/" + action + "/", {
    method: "POST", credentials: "same-origin", cache: "no-store",
    headers: { "X-CSRFToken": cookie?.slice("csrftoken=".length) || csrf || "" },
    body: new URLSearchParams(body),
  });
}

async function refreshAccess() {
  const refresh = async () => {
    const response = await authRequest("refresh");
    if (response.ok) accessToken = (await response.json()).access;
    else if (response.status === 401) {
      const logout = await authRequest("logout");
      if (!logout.ok) throw new Error("Please reload the page to sign in again.");
      accessToken = undefined;
    } else throw new Error("Could not refresh your sign-in. Please try again.");
  };
  if (!pendingRefresh) {
    const result = navigator.locks ? navigator.locks.request("wisdom-auth-refresh", refresh) : refresh();
    pendingRefresh = result.finally(() => { pendingRefresh = undefined; });
  }
  await pendingRefresh;
}

export async function requestPage(url, { body, csrf, signal } = {}) {
  const target = new URL(url, window.location.origin);
  if (target.origin !== window.location.origin) throw new Error("Invalid store URL.");
  if (body && ["/register/", "/login/", "/logout/"].includes(target.pathname)) {
    const action = target.pathname.slice(1, -1);
    const response = await authRequest(action, body, csrf);
    if (!response.headers.get("content-type")?.includes("application/json")) throw new Error("Reload the page and try again.");
    const result = await response.json();
    if (result.errors) {
      const page = await requestPage(url);
      page.data.errors = result.errors;
      page.data.username = new URLSearchParams(body).get("username");
      return page;
    }
    if (!response.ok) throw new Error("Could not update your sign-in.");
    accessToken = result.access;
    const next = new URL(target.searchParams.get("next") || "/", window.location.origin);
    return requestPage(next.origin === window.location.origin ? next.pathname + next.search : "/");
  }
  const options = { signal, headers: { Accept: "application/json" }, credentials: "same-origin", cache: "no-store" };
  if (body) {
    options.method = "POST";
    options.body = new URLSearchParams(body);
    options.headers["X-CSRFToken"] = csrf;
  }
  if (accessToken) options.headers.Authorization = "Bearer " + accessToken;
  let response = await fetch(url, options);
  if (response.status === 401) {
    await refreshAccess();
    if (accessToken) options.headers.Authorization = "Bearer " + accessToken;
    else delete options.headers.Authorization;
    response = await fetch(url, options);
  }
  if (response.status === 401) throw new Error("Please sign in again.");
  if (response.headers.get("content-type")?.includes("application/json")) return response.json();
  if (response.status === 404) throw new Error("We couldn’t find this page.");
  if (response.status === 403) throw new Error("Your session changed. Reload the page and try again.");
  throw new Error("The store couldn’t complete this request. Please try again.");
}

export function beginPayment(reference, email, csrf) {
  // Native navigation follows Django’s redirect to the provider without exposing the secret to the browser.
  const form = document.createElement("form");
  form.method = "POST";
  form.action = orderUrl(reference) + "pay/";
  for (const [name, value] of Object.entries({ email, csrfmiddlewaretoken: csrf })) {
    const field = document.createElement("input");
    field.type = "hidden";
    field.name = name;
    field.value = value;
    form.append(field);
  }
  document.body.append(form);
  form.submit();
}

import { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Link, useLocation, useNavigate } from "react-router-dom";
import { ArrowUpRight, LogOut, ShoppingBag, UserRound } from "lucide-react";
import { Button } from "./components/ui/button";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle, SheetTrigger } from "./components/ui/sheet";
import { Account } from "./account";
import { Cart, CartLines } from "./cart";
import { Checkout, Order, Orders } from "./orders";
import { Catalogue, Product } from "./shop";
import { Store, requestPage } from "./store";
import "./styles.css";

const initial = JSON.parse(document.getElementById("store-page").textContent);
const screens = { catalogue: Catalogue, product: Product, cart: Cart, checkout: Checkout, order: Order, orders: Orders,
  login: Account, register: Account };
const pageTitles = { catalogue: "Shop", cart: "Your cart", checkout: "Checkout", order: "Order details", orders: "Your orders",
  login: "Sign in", register: "Create account" };

function Storefront() {
  const location = useLocation();
  const navigate = useNavigate();
  const [page, setPage] = useState(initial);
  const [meta, setMeta] = useState(initial);
  const [notices, setNotices] = useState(initial.messages);
  const [error, setError] = useState("");
  const [routeError, setRouteError] = useState("");
  const [cart, setCart] = useState(initial.page === "cart" ? initial.data : null);
  const [sheet, setSheet] = useState(false);
  const [cartLoading, setCartLoading] = useState(false);
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(false);
  const posting = useRef(false);
  const drawerRequest = useRef(0);
  const handoff = useRef(initial);
  const main = useRef(null);
  const path = location.pathname + location.search;

  function updatePage(next) {
    setPage(next); setMeta(next); setNotices(next.messages); setError(""); setRouteError("");
    if (next.page === "cart") setCart(next.data);
  }
  function goToResponse(next) {
    if (next.url === path) { updatePage(next); return; }
    handoff.current = next;
    navigate(next.url);
  }
  useEffect(() => {
    let current = true;
    const controller = new AbortController();
    setSheet(false); setCartLoading(false); setError(""); setRouteError("");
    drawerRequest.current++;
    const queued = handoff.current;
    handoff.current = null;
    if (queued?.url === path) {
      updatePage(queued); setLoading(false);
    } else {
      setLoading(true);
      requestPage(path, { signal: controller.signal }).then(next => {
        if (!current) return;
        if (next.url !== path) { handoff.current = next; navigate(next.url, { replace: true }); }
        else updatePage(next);
      }).catch(e => { if (current) setRouteError(e.message); })
        .finally(() => { if (current) setLoading(false); });
    }
    return () => { current = false; controller.abort(); };
  }, [path, navigate]);

  useEffect(() => {
    if (page.url !== path || loading) return;
    document.title = (pageTitles[page.page] || page.data.name || "Shop") + " · Wisdom Store";
    if (location.hash === "#catalogue") document.getElementById("catalogue")?.scrollIntoView();
    else if (location.key !== "default") {
      window.scrollTo(0, 0);
      main.current?.focus({ preventScroll: true });
    }
  }, [page, path, loading, location.hash, location.key]);

  useEffect(() => {
    if (page.page !== "order" || page.url !== path || page.data.status !== "pending" ||
        page.data.latest?.status !== "pending") return;
    const controller = new AbortController();
    let checking = false;
    async function checkLocalStatus() {
      if (document.hidden || checking) return;
      checking = true;
      try {
        const next = await requestPage(path, { signal: controller.signal });
        if (controller.signal.aborted) return;
        if (next.page !== "order") {
          handoff.current = next;
          navigate(next.url, { replace: true });
        } else if (next.data.status !== page.data.status || next.data.latest?.status !== "pending") {
          updatePage(next);
        }
      } catch {
        // Keep the last known state during a network interruption and retry on the next tick.
      } finally { checking = false; }
    }
    const timer = window.setInterval(checkLocalStatus, 10000);
    document.addEventListener("visibilitychange", checkLocalStatus);
    return () => {
      controller.abort();
      window.clearInterval(timer);
      document.removeEventListener("visibilitychange", checkLocalStatus);
    };
  }, [page, path, navigate]);

  async function submit(url, body, beforeRoute) {
    if (posting.current) return;
    posting.current = true; setBusy(true); setError("");
    try {
      const next = await requestPage(url, { body, csrf: meta.csrf });
      if (!beforeRoute?.(next)) goToResponse(next);
    } catch (e) { setError(e.message); }
    finally { posting.current = false; setBusy(false); }
  }

  async function openDrawer(open) {
    const version = ++drawerRequest.current;
    setSheet(open); setError("");
    if (!open) { setCartLoading(false); return; }
    setCartLoading(true);
    try {
      const next = await requestPage("/cart/");
      if (version === drawerRequest.current) { setCart(next.data); setMeta(next); setNotices(next.messages); }
    } catch (e) { if (version === drawerRequest.current) setError(e.message); }
    finally { if (version === drawerRequest.current) setCartLoading(false); }
  }

  async function mutateCart(id, operation, reveal = false) {
    if (posting.current) return;
    posting.current = true; setBusy(true); setError("");
    drawerRequest.current++; setCartLoading(false);
    try {
      const next = await requestPage("/cart/" + id + "/", { body: { operation }, csrf: meta.csrf });
      setCart(next.data); setMeta(next); setNotices(next.messages);
      if (page.page === "cart") setPage(next);
      if (reveal) setSheet(true);
    } catch (e) { setError(e.message); }
    finally { posting.current = false; setBusy(false); }
  }

  const Screen = screens[page.page];
  const navigating = loading || page.url !== path;
  const notifications = <>{notices.map((message, i) => <p key={i} className="my-3 rounded-md bg-[#eef4ed] px-4 py-3" role="status">{message}</p>)}
    {error && <p className="my-3 rounded-md bg-[#eef4ed] px-4 py-3 text-destructive" role="alert">{error}</p>}</>;
  return <Store.Provider value={{ user: meta.user, csrf: meta.csrf, mutateCart, submit, busy }}>
    <a className="sr-only focus:not-sr-only focus:absolute focus:top-2 focus:left-2 focus:z-60 focus:bg-white focus:p-3" href="#main">Skip to content</a>
    <header className="border-b border-border"><div className="mx-auto w-[min(1240px,calc(100%_-_clamp(32px,8vw,112px)))] flex min-h-[76px] items-center gap-[clamp(1rem,5vw,5rem)] max-[700px]:min-h-[62px] max-[700px]:gap-3 max-[420px]:flex-wrap max-[420px]:gap-1.5 max-[420px]:py-1.5 [&_nav]:flex [&_nav]:items-center [&_nav]:gap-6 max-[700px]:[&_nav]:gap-3 [&_nav_a]:py-2 [&_nav_a]:text-sm [&_nav_a]:font-semibold [&_nav_a:hover]:underline [&_nav_a[aria-current]]:underline max-[355px]:[&_nav_a:first-child]:hidden">
      <Link className="inline-flex items-center gap-2 whitespace-nowrap text-[clamp(1rem,2vw,1.45rem)] font-bold tracking-tight [&_b]:-skew-x-6 [&_b]:text-[1.6em] [&_b]:font-black [&_b]:text-primary" to="/" aria-label="Wisdom Store home"><b aria-hidden="true">W</b>Wisdom Store</Link>
      <nav aria-label="Store"><Link aria-current={page.page === "catalogue" ? "page" : undefined} to="/#catalogue">Shop</Link>
        <Link aria-current={page.page === "orders" ? "page" : undefined} to="/orders/">Orders</Link></nav>
      <div className="ml-auto flex items-center gap-1 max-[420px]:gap-0 [&_svg]:size-5">
        {meta.user?.staff && <a className="inline-flex items-center gap-1 rounded-md px-2 py-2 text-sm font-semibold text-primary hover:underline" href="/admin/">Manage products <ArrowUpRight aria-hidden="true" /></a>}
        {meta.user ? <Button size="icon" variant="ghost" title={"Sign out " + meta.user.name} aria-label="Sign out" disabled={busy}
          onClick={() => submit("/logout/", {})}><LogOut /></Button> :
          <Button asChild size="icon" variant="ghost"><Link to="/login/" aria-label="Sign in" title="Sign in"><UserRound /></Link></Button>}
        <Sheet open={sheet} onOpenChange={openDrawer}><SheetTrigger asChild>
          <Button variant="ghost" className="gap-1 px-2 [&_span]:min-w-5 [&_span]:rounded-full [&_span]:bg-primary [&_span]:text-xs [&_span]:text-primary-foreground" aria-label={`Open cart, ${meta.cartCount} items`}><ShoppingBag /><span>{meta.cartCount}</span></Button>
        </SheetTrigger><SheetContent className="overflow-y-auto p-6 max-[420px]:p-4 [&_[data-slot=sheet-header]]:p-0 [&_[data-slot=sheet-title]]:text-2xl w-full sm:max-w-[450px]">
          <SheetHeader><SheetTitle>Your cart</SheetTitle><SheetDescription className="sr-only">Review items and quantities before checkout.</SheetDescription></SheetHeader>
          {notifications}{cartLoading ? <p role="status">Loading your cart…</p> : cart && <CartLines data={cart} close={() => setSheet(false)} />}
          <Link className="inline-flex items-center gap-1.5 font-semibold text-primary underline underline-offset-2" to="/cart/" onClick={() => setSheet(false)}>View full cart</Link>
        </SheetContent></Sheet>
      </div>
    </div></header>
    <main ref={main} id="main" className="mx-auto w-[min(1240px,calc(100%_-_clamp(32px,8vw,112px)))] flex-1 focus:outline-none" tabIndex={-1} aria-busy={navigating}>
      {!sheet && notifications}
      {routeError ? <div className="py-[clamp(1.7rem,4vw,3.8rem)] [&_h1]:mb-6 [&_h1]:text-[clamp(2rem,4vw,3.15rem)] [&_h1]:font-bold [&_h1]:leading-tight [&_h1]:tracking-tight"><h1>Page unavailable</h1><p role="alert">{routeError}</p><a className="inline-flex items-center gap-1.5 font-semibold text-primary underline underline-offset-2" href={path}>Reload page</a></div>
        : navigating ? <p className="py-[clamp(1.7rem,4vw,3.8rem)] [&_h1]:mb-6 [&_h1]:text-[clamp(2rem,4vw,3.15rem)] [&_h1]:font-bold [&_h1]:leading-tight [&_h1]:tracking-tight text-muted-foreground" role="status">Loading…</p>
        : <Screen key={page.page + path} data={page.data} register={page.page === "register"} />}
    </main>
    <footer className="mt-4 border-t border-border py-6 text-sm text-muted-foreground [&>div]:flex [&>div]:items-center [&>div]:justify-between [&>div]:gap-3"><div className="mx-auto w-[min(1240px,calc(100%_-_clamp(32px,8vw,112px)))]"><strong>Wisdom Store</strong><span>Prices in NGN</span></div></footer>
  </Store.Provider>;
}
createRoot(document.getElementById("store-app")).render(<BrowserRouter><Storefront /></BrowserRouter>);

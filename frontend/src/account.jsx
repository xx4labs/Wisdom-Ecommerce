import { Link, useLocation } from "react-router-dom";
import { Button } from "./components/ui/button";
import { Input } from "./components/ui/input";
import { BackLink, Errors } from "./common";
import { useStore } from "./store";

export function Account({ data, register }) {
  const { submit, busy } = useStore();
  const location = useLocation();
  const switchPath = (register ? "/login/" : "/register/") + (data.next ? "?next=" + encodeURIComponent(data.next) : "");
  const title = register ? "Create account" : "Sign in";
  return <section className="py-[clamp(1.7rem,4vw,3.8rem)] [&_h1]:mb-6 [&_h1]:text-[clamp(2rem,4vw,3.15rem)] [&_h1]:font-bold [&_h1]:leading-tight [&_h1]:tracking-tight mx-auto max-w-[25rem]"><BackLink /><h1>{title}</h1>
    <form className="grid content-start gap-4 [&_label]:grid [&_label]:gap-2 [&_label]:font-semibold [&_input]:w-full [&_textarea]:w-full [&_input]:font-normal [&_textarea]:font-normal" onSubmit={event => {
      event.preventDefault();
      submit(location.pathname + location.search, new FormData(event.currentTarget));
    }}>
      {data.next && <input type="hidden" name="next" value={data.next} />}
      <Errors errors={data.errors} name="__all__" />
      <label>Username<Input name="username" autoComplete="username" autoCapitalize="none" spellCheck="false" maxLength={150} required defaultValue={data.username} /></label>
      <Errors errors={data.errors} name="username" />
      <label>Password<Input name={register ? "password1" : "password"} autoComplete={register ? "new-password" : "current-password"} type="password" required /></label>
      <Errors errors={data.errors} name={register ? "password1" : "password"} />
      {register && <><label>Confirm password<Input name="password2" autoComplete="new-password" type="password" required /></label>
        <Errors errors={data.errors} name="password2" /></>}
      <Button disabled={busy} type="submit" size="lg">{title}</Button>
      <Link className="inline-flex items-center gap-1.5 font-semibold text-primary underline underline-offset-2" to={switchPath}>{register ? "Already have an account? Sign in" : "New here? Create an account"}</Link>
    </form></section>;
}

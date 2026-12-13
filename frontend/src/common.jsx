import { Link } from "react-router-dom";
import { ArrowLeft, Package } from "lucide-react";
import { Button } from "./components/ui/button";

export function ProductPhoto({ image, name, className = "" }) {
  return image
    ? <img className={className} src={image} alt={name} />
    : <div className={`grid place-items-center text-muted-foreground ${className}`} aria-label={name}><Package aria-hidden="true" /></div>;
}

export function BackLink({ to = "/", children = "Shop" }) {
  return <Link className="mb-5 inline-flex items-center gap-1.5 text-sm font-semibold text-primary underline-offset-2 hover:underline" to={to}><ArrowLeft size={16} />{children}</Link>;
}

export function Errors({ errors, name }) {
  return errors?.[name]?.length ? <p className="text-destructive" role="alert">{errors[name].join(" ")}</p> : null;
}

export function Empty({ title, children, action = "Shop essentials", to = "/#catalogue" }) {
  return <div className="grid justify-items-start gap-3 py-10 [&_h2]:text-xl [&_h2]:font-bold"><h2>{title}</h2>{children && <p>{children}</p>}
    <Button asChild><Link to={to}>{action}</Link></Button></div>;
}

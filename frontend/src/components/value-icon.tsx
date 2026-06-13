import { Award, Heart, Rocket, ShieldCheck, Users, Zap, Sprout, type LucideIcon } from "lucide-react";

const MAP: Record<string, LucideIcon> = {
  "ti-heart": Heart,
  "ti-rocket": Rocket,
  "ti-shield-check": ShieldCheck,
  "ti-users": Users,
  "ti-bolt": Zap,
  "ti-plant-2": Sprout,
};

export function ValueIcon({ icon, className = "h-3.5 w-3.5" }: { icon?: string | null; className?: string }) {
  const Icon = (icon && MAP[icon]) || Award;
  return <Icon className={className} aria-hidden />;
}

import { Slot } from "@radix-ui/react-slot";
import { cva } from "class-variance-authority";
import type { ButtonHTMLAttributes } from "react";
const styles = cva("btn", {
  variants: { variant: { default: "primary", outline: "outline" } },
  defaultVariants: { variant: "outline" },
});
export function Button({
  asChild = false,
  variant = "outline",
  className = "",
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & {
  asChild?: boolean;
  variant?: "default" | "outline";
}) {
  const Tag = asChild ? Slot : "button";
  return <Tag className={styles({ variant, className })} {...props} />;
}

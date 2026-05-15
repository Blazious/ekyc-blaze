import { cn } from "@/lib/utils"

export function Badge({
  children,
  className
}: {
  children: React.ReactNode
  className?: string
}) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full px-4 py-2 text-xs font-bold uppercase tracking-wider bg-gradient-to-r from-blue-500/20 to-cyan-500/20 border border-blue-500/30 text-blue-200 hover:from-blue-500/30 hover:to-cyan-500/30 transition-all",
        className
      )}
    >
      {children}
    </span>
  )
}

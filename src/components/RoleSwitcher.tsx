import { cn } from "../utils";
import type { AgentRole } from "../api";
import { motion } from "motion/react";

interface RoleSwitcherProps {
  selectedRole: AgentRole;
  roleLocked: boolean;
  onSelectRole: (role: AgentRole) => void;
}

export function RoleSwitcher({ selectedRole, roleLocked, onSelectRole }: RoleSwitcherProps) {
  return (
    <div className="relative flex items-center bg-white/40 backdrop-blur-md rounded-full p-1 border border-white/50 shadow-sm pointer-events-auto">
      <button
        onClick={() => !roleLocked && onSelectRole("owl")}
        className={cn(
          "relative z-10 px-4 py-1.5 rounded-full text-sm font-medium transition-colors duration-300",
          selectedRole === "owl" ? "text-slate-800" : "text-slate-500 hover:text-slate-700",
        )}
      >
        猫头鹰
      </button>

      <button
        onClick={() => !roleLocked && onSelectRole("capybara")}
        className={cn(
          "relative z-10 px-4 py-1.5 rounded-full text-sm font-medium transition-colors duration-300",
          selectedRole === "capybara" ? "text-slate-800" : "text-slate-500 hover:text-slate-700",
        )}
      >
        水豚
      </button>

      <motion.div
        className="absolute top-1 bottom-1 w-[calc(50%-4px)] rounded-full bg-white/80 border border-white/90 shadow-sm z-0"
        animate={{
          left: selectedRole === "owl" ? "4px" : "calc(50%)",
        }}
        transition={{ type: "spring", stiffness: 400, damping: 30 }}
      />
    </div>
  );
}

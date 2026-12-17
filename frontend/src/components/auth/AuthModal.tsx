"use client";

import React, { useEffect, useRef, useState } from "react";
import SplitAuthView from "@/components/auth/SplitAuthView";
import type { ModalOrigin } from "@/context/AuthModalContext";

interface AuthModalProps {
  isOpen: boolean;
  initialMode?: "signin" | "signup";
  origin?: ModalOrigin | null;
  onClose: () => void;
  onSwitchMode?: (mode: "signin" | "signup") => void;
}

export default function AuthModal({
  isOpen,
  initialMode = "signin",
  origin = null,
  onClose,
  onSwitchMode,
}: AuthModalProps) {
  const [closing, setClosing] = useState(false);
  const closeTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    if (isOpen) {
      setClosing(false);
      document.body.style.overflow = "hidden";
      document.documentElement.style.overflow = "hidden";
    } else {
      document.body.style.overflow = "";
      document.documentElement.style.overflow = "";
    }
    return () => {
      if (closeTimerRef.current) clearTimeout(closeTimerRef.current);
      document.body.style.overflow = "";
      document.documentElement.style.overflow = "";
    };
  }, [isOpen]);

  const finishClose = () => {
    if (closeTimerRef.current) {
      clearTimeout(closeTimerRef.current);
      closeTimerRef.current = null;
    }
    setClosing(false);
    onClose();
  };

  const handleRequestClose = () => {
    if (closing) return;
    setClosing(true);
    closeTimerRef.current = setTimeout(finishClose, 480);
  };

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape" && isOpen) {
        handleRequestClose();
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isOpen, closing]);

  if (!isOpen) return null;

  const overlayStyle = origin
    ? ({
        "--mb-origin-x": `${origin.x}px`,
        "--mb-origin-y": `${origin.y}px`,
      } as React.CSSProperties)
    : undefined;

  return (
    <div
      className={`mb-split-overlay ${closing ? "mb-split-overlay-closing" : ""}`}
      style={overlayStyle}
      onAnimationEnd={(e) => {
        if (closing && e.target === e.currentTarget) {
          finishClose();
        }
      }}
      role="dialog"
      aria-modal="true"
      aria-label={initialMode === "signup" ? "Create your store" : "Sign in"}
    >
      <SplitAuthView
        initialMode={initialMode}
        onClose={handleRequestClose}
        onSwitchMode={onSwitchMode}
      />
    </div>
  );
}

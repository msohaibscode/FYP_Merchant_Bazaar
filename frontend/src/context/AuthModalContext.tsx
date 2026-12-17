"use client";

import React, { createContext, useContext, useState } from "react";
import AuthModal from "@/components/auth/AuthModal";

export interface ModalOrigin {
  x: number;
  y: number;
}

interface AuthModalContextType {
  openSignIn: (e?: React.MouseEvent<HTMLElement>) => void;
  openSignUp: (e?: React.MouseEvent<HTMLElement>) => void;
  closeModal: () => void;
  isModalOpen: boolean;
}

const AuthModalContext = createContext<AuthModalContextType>({
  openSignIn: () => {},
  openSignUp: () => {},
  closeModal: () => {},
  isModalOpen: false,
});

function getOriginFromEvent(e?: React.MouseEvent<HTMLElement>): ModalOrigin | null {
  if (!e?.currentTarget) return null;
  const rect = e.currentTarget.getBoundingClientRect();
  return {
    x: Math.round(rect.left + rect.width / 2),
    y: Math.round(rect.top + rect.height / 2),
  };
}

export function AuthModalProvider({ children }: { children: React.ReactNode }) {
  const [modalMode, setModalMode] = useState<"signin" | "signup" | null>(null);
  const [origin, setOrigin] = useState<ModalOrigin | null>(null);

  const openSignIn = (e?: React.MouseEvent<HTMLElement>) => {
    setOrigin(getOriginFromEvent(e));
    setModalMode("signin");
  };

  const openSignUp = (e?: React.MouseEvent<HTMLElement>) => {
    setOrigin(getOriginFromEvent(e));
    setModalMode("signup");
  };

  const closeModal = () => setModalMode(null);

  return (
    <AuthModalContext.Provider
      value={{
        openSignIn,
        openSignUp,
        closeModal,
        isModalOpen: modalMode !== null,
      }}
    >
      {children}
      <AuthModal
        isOpen={modalMode !== null}
        initialMode={modalMode || "signin"}
        origin={origin}
        onClose={closeModal}
        onSwitchMode={(mode) => setModalMode(mode)}
      />
    </AuthModalContext.Provider>
  );
}

export function useAuthModal() {
  const context = useContext(AuthModalContext);
  if (!context) {
    throw new Error("useAuthModal must be used within an AuthModalProvider");
  }
  return context;
}

import type { ReactNode } from "react";
import { Drawer } from "vaul";

export interface FilterSheetProps {
  isOpen: boolean;
  onOpenChange: (isOpen: boolean) => void;
  children: ReactNode;
}

export function FilterSheet({ isOpen, onOpenChange, children }: FilterSheetProps) {
  return (
    <Drawer.Root open={isOpen} onOpenChange={onOpenChange}>
      <Drawer.Portal>
        <Drawer.Overlay className="fixed inset-0 z-40 bg-dim-media" />
        <Drawer.Content className="glass glass-sheet fixed inset-x-0 bottom-0 z-50 flex max-h-[92dvh] flex-col rounded-t-xl outline-none">
          <div
            aria-hidden="true"
            className="mx-auto mt-2 h-1.5 w-10 shrink-0 rounded-full bg-separator"
          />
          <div className="flex items-center justify-between px-4 pt-2 pb-1">
            <Drawer.Title className="text-title-3 font-semibold text-label">Filtros</Drawer.Title>
            <Drawer.Close className="pressable min-h-11 px-2 text-body text-accent">
              Cerrar
            </Drawer.Close>
          </div>
          <Drawer.Description className="sr-only">
            Ajusta lo que debe cumplir un departamento. El botón de abajo dice cuántos verás.
          </Drawer.Description>
          <div className="overflow-y-auto px-4 pt-2">{children}</div>
        </Drawer.Content>
      </Drawer.Portal>
    </Drawer.Root>
  );
}

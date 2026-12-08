import { useEffect, useRef, useState } from "react";
import { ExternalLink, Menu, X } from "lucide-react";
import { NAV_LINKS } from "../data/content";

export function Navbar() {
  const [drawerOpen, setDrawerOpen] = useState(false);
  const drawerRef = useRef<HTMLDialogElement | null>(null);
  const triggerRef = useRef<HTMLButtonElement | null>(null);

  useEffect(() => {
    const dialog = drawerRef.current;
    if (!dialog) return;

    const handleClose = () => {
      setDrawerOpen(false);
    };

    // Light dismiss pointerdown/pointerup fallback when closedby="any" is unavailable
    let pressedOutside = false;
    const isOutside = (e: PointerEvent) => {
      const rect = dialog.getBoundingClientRect();
      return e.clientX < rect.left || e.clientX > rect.right || e.clientY < rect.top || e.clientY > rect.bottom;
    };
    const onPointerDown = (e: PointerEvent) => {
      pressedOutside = isOutside(e);
    };
    const onPointerUp = (e: PointerEvent) => {
      if (pressedOutside && isOutside(e) && dialog.open) {
        dialog.close();
      }
      pressedOutside = false;
    };

    dialog.addEventListener("close", handleClose);
    dialog.addEventListener("pointerdown", onPointerDown);
    dialog.addEventListener("pointerup", onPointerUp);
    return () => {
      dialog.removeEventListener("close", handleClose);
      dialog.removeEventListener("pointerdown", onPointerDown);
      dialog.removeEventListener("pointerup", onPointerUp);
    };
  }, []);

  const openMenu = () => {
    const dialog = drawerRef.current;
    if (!dialog || dialog.open) return;
    dialog.showModal();
    setDrawerOpen(true);
  };

  const closeMenu = () => {
    const dialog = drawerRef.current;
    if (dialog?.open) {
      dialog.close();
    }
    setDrawerOpen(false);
  };

  const navigateFromDrawer = (href: string) => {
    closeMenu();
    const target = document.querySelector(href);
    if (target) {
      target.scrollIntoView({ behavior: "auto", block: "start" });
    }
  };

  return (
    <header className="sticky top-0 z-30 border-b border-[#1E352D] bg-[#0B1210]/92 backdrop-blur-md">
      <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-4 py-2.5 sm:px-6 lg:px-8">
        <a
          href="#top"
          className="inline-flex min-h-11 items-center gap-2 rounded-lg px-1 no-underline"
        >
          <img
            src="./brand/logo.svg"
            alt="Reval"
            width={112}
            height={44}
            className="block h-7 w-auto sm:h-8"
          />
        </a>

        <nav aria-label="Primary" className="hidden items-center gap-1 md:flex">
          {NAV_LINKS.map((item) => (
            <a
              key={item.href}
              href={item.href}
              className="inline-flex min-h-11 items-center whitespace-nowrap rounded-lg px-3 py-2 text-sm font-medium text-[#A5BBAE] hover:bg-[#111C18] hover:text-[#55E6A5]"
            >
              {item.label}
            </a>
          ))}
          <a
            href="https://github.com/slightlybroke/reval"
            target="_blank"
            rel="noreferrer"
            className="inline-flex min-h-11 items-center gap-1.5 whitespace-nowrap rounded-lg px-3 py-2 text-sm font-medium text-[#A5BBAE] hover:bg-[#111C18] hover:text-[#EDF7F1]"
          >
            GitHub
            <ExternalLink className="h-3.5 w-3.5 text-[#55E6A5]" aria-hidden="true" />
          </a>
        </nav>

        <div className="flex items-center gap-2.5">
          <a
            href="#quickstart"
            className="hidden min-h-11 items-center rounded-lg bg-[#55E6A5] px-4 py-2 text-xs font-semibold text-[#0B1210] hover:bg-[#72EEB7] sm:inline-flex"
          >
            Get started
          </a>

          <button
            ref={triggerRef}
            type="button"
            onClick={openMenu}
            aria-label="Open menu"
            aria-expanded={drawerOpen}
            aria-controls="mobile-nav-drawer"
            className="inline-flex min-h-11 min-w-11 items-center justify-center rounded-lg border border-[#1E352D] bg-[#111C18] text-[#EDF7F1] hover:border-[#55E6A5] md:hidden"
          >
            <Menu className="h-5 w-5" aria-hidden="true" />
          </button>
        </div>
      </div>

      {/* Mobile Modal Drawer using native <dialog> */}
      <dialog
        ref={drawerRef}
        id="mobile-nav-drawer"
        aria-labelledby="mobile-nav-title"
        closedby="any"
        className="reval-drawer"
      >
        <div className="flex h-full flex-col justify-between gap-6">
          <div>
            <div className="flex items-center justify-between border-b border-[#1E352D] pb-4">
              <div className="flex items-center gap-2">
                <img src="./brand/logo.svg" alt="" width={88} height={34} className="h-6 w-auto" />
                <h2 id="mobile-nav-title" className="font-mono text-xs uppercase tracking-wider text-[#A5BBAE]">
                  Navigation
                </h2>
              </div>
              <button
                type="button"
                onClick={closeMenu}
                aria-label="Close menu"
                autoFocus
                className="inline-flex min-h-11 min-w-11 items-center justify-center rounded-lg border border-[#1E352D] bg-[#111C18] text-[#EDF7F1] hover:border-[#55E6A5]"
              >
                <X className="h-5 w-5" aria-hidden="true" />
              </button>
            </div>

            <nav aria-label="Mobile" className="mt-5 flex flex-col gap-1.5">
              {NAV_LINKS.map((item) => (
                <a
                  key={item.href}
                  href={item.href}
                  onClick={(e) => {
                    e.preventDefault();
                    navigateFromDrawer(item.href);
                  }}
                  className="flex min-h-11 items-center rounded-lg px-3 py-2.5 text-base font-medium text-[#EDF7F1] hover:bg-[#111C18] hover:text-[#55E6A5]"
                >
                  {item.label}
                </a>
              ))}
              <a
                href="https://github.com/slightlybroke/reval"
                target="_blank"
                rel="noreferrer"
                className="flex min-h-11 items-center justify-between rounded-lg px-3 py-2.5 text-base font-medium text-[#EDF7F1] hover:bg-[#111C18] hover:text-[#55E6A5]"
              >
                <span>GitHub Repository</span>
                <ExternalLink className="h-4 w-4 text-[#55E6A5]" aria-hidden="true" />
              </a>
            </nav>
          </div>

          <div className="border-t border-[#1E352D] pt-4">
            <a
              href="#quickstart"
              onClick={(e) => {
                e.preventDefault();
                navigateFromDrawer("#quickstart");
              }}
              className="flex min-h-11 w-full items-center justify-center rounded-lg bg-[#55E6A5] px-4 py-2.5 text-sm font-semibold text-[#0B1210] hover:bg-[#72EEB7]"
            >
              Get started
            </a>
          </div>
        </div>
      </dialog>
    </header>
  );
}

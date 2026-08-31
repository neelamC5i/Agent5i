import { useEffect } from "react";
import { useRouter } from "next/navigation";

export const useUnsavedChangesWarning = (hasUnsavedChanges: boolean) => {
  const router = useRouter();

  useEffect(() => {
    const handleBeforeUnload = (e: BeforeUnloadEvent) => {
      if (hasUnsavedChanges) {
        e.preventDefault();
        e.returnValue = ""; 
      }
    };

    const handleRouteChange = (url:string) => {
      if (hasUnsavedChanges) {
        const confirmation = window.confirm(
          "You have unsaved changes. Are you sure you want to leave this page?"
        );
        if (!confirmation) {
          throw `Navigation to ${url} aborted due to unsaved changes.`;
        }
      }
    };

    window.addEventListener("beforeunload", handleBeforeUnload);

    const originalPush = router.push;
    router.push = new Proxy(originalPush, {
      apply: (target, thisArg, args) => {
        const [url] = args;
        handleRouteChange(url);
        return Reflect.apply(target, thisArg, args);
      },
    });

    return () => {
      window.removeEventListener("beforeunload", handleBeforeUnload);
      router.push = originalPush; // Restore original router.push
    };
  }, [hasUnsavedChanges, router]);
};

import IdleTimeout from "@/components/commonpage/idleTimeout";
import { useEffect, useState } from "react";
import { cookieUtils } from "@/lib/cookieUtils";

const IdleDetectionComponent: React.FC = () => {
  const [isIdle, setIsIdle] = useState(false);
  const [openDialog, setOpenDialog] = useState(false);

  useEffect(() => {
    let timer: NodeJS.Timeout;

    const resetTimer = () => {
      if (isIdle) setIsIdle(false);
      clearTimeout(timer);
      timer = setTimeout(() => {
        setIsIdle(true);
        sessionStorage.clear();
        localStorage.clear();
        cookieUtils.remove("access-token");
        cookieUtils.remove("refresh-token");
        cookieUtils.remove("permissions");
        cookieUtils.remove("loginStatus");
        cookieUtils.remove("llmConnections");
        setOpenDialog(true);
      }, 12 * 60 * 60 * 1000); // 12 hours
    };

    const activityEvents: string[] = ["mousemove", "keydown", "scroll", "click"];

    activityEvents.forEach((event) => document.addEventListener(event, resetTimer));

    resetTimer();

    return () => {
      clearTimeout(timer);
      activityEvents.forEach((event) => document.removeEventListener(event, resetTimer));
    };
  }, [isIdle]);

  return <IdleTimeout openDialog={openDialog} />;
};

export default IdleDetectionComponent;

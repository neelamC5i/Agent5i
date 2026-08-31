import { getResetPass } from "@/app/services/auth/resetPassword";
import { useToast } from "@/hooks/use-toast";
import React, { useState } from "react";
import BackArrow from "../icons/backArrow";
import { Button } from "../ui/button";

type Props = {
  setForgotPassword: (forgotPassword: boolean) => void;
};
const ForgotPassword = ({ setForgotPassword }: Props) => {
  const { toast } = useToast();
  const [email, setEmail] = useState("");

  const GENERIC_RESET_MESSAGE = "If an account exists for this email, you will receive a reset link shortly.";

  const handleResetPassword = (e: any) => {
    e.preventDefault();
    if (!email) {
      toast({
        title: "Error",
        description: "Please enter your email.",
        variant: "destructive",
        duration: 2000
      });
      return;
    }
    const payload = JSON.stringify({
      email: email.toLowerCase()
    });
    getResetPass(payload)
      .then(() => {
        toast({
          title: "Success",
          description: GENERIC_RESET_MESSAGE,
          variant: "success",
          duration: 4000
        });
        setForgotPassword(false);
      })
      .catch((error) => {
        console.error("Error calling forgot password API:", error);
        toast({
          title: "Success",
          description: GENERIC_RESET_MESSAGE,
          variant: "success",
          duration: 4000
        });
        setForgotPassword(false);
      });
  };
  return (
    <div>
      <form className="flex flex-col  gap-6 justify-center" method={"POST"}>
        <div className="w-full">
          <input
            type="text"
            className=" border-b-primary bg-primary-foreground rounded-sm focus-visible:outline-none focus-visible:border-b-2 w-full p-2 text-sm"
            name="resetEmail"
            id="resetEmail"
            placeholder="Email Id"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
        </div>
        <div className="flex justify-between items-center my-auto">
          <div className="text-center text-sm flex flex-row ">
            <BackArrow className="w-4 h-4 items-center my-auto" />
            <span onClick={() => setForgotPassword(false)} className="cursor-pointer font-semibold">
              Back to Login
            </span>
          </div>
          <div className="self-center">
            <Button onClick={handleResetPassword} className="py-2 px-6 rounded bg-primary mt-2 font-semibold">
              Reset My Password
            </Button>
          </div>
        </div>
      </form>
    </div>
  );
};

export default ForgotPassword;

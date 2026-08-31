"use client";
import { useRouter } from "next/navigation";
import React, { useState, useEffect } from "react";
import bgImage from "../../../public/bgimg.png";
import Image from "next/image";
import { getCheckToken, getResetPassPage } from "@/app/services/auth/resetPassword";
import { useToast } from "@/hooks/use-toast";
import { Toaster } from "@/components/ui/toaster";

interface Props {
  token: string;
  userId: string;
}
export const Resetpass = (props: Props) => {
  const { toast } = useToast();
  const { token, userId } = props;
  const router = useRouter();
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [isLinkValid, setIsLinkValid] = useState(false);

  useEffect(() => {
    checkLinkValidity();
  }, []);

  const checkLinkValidity = () => {
    const requestOptions = {
      token: token,
      userId: userId
    };
    getCheckToken(requestOptions)
      .then((data) => {
        if (data.token_status === "Token Valid") {
          setIsLinkValid(true);
        } else {
          setIsLinkValid(false);
          toast({
            title: "Error!",
            description: "Link has expired, Please go back to Login",
            variant: "destructive",
            duration: 2000
          });
        }
      })
      .catch((err: any) => {
        console.log(err);
      });
  };

  const resetPassword = (e: any) => {
    e.preventDefault();
    
    // Check if passwords match
    if (newPassword !== confirmPassword) {
      toast({
        title: "Error!",
        description: "Password and Confirm Password must match.",
        variant: "destructive",
        duration: 2000
      });
      return;
    }
    
    // Password strength validation
    const passwordRegex = /^(?=.*[A-Z]).{8,}$/;
    if (!passwordRegex.test(newPassword)) {
      toast({
        title: "Error!",
        description: "Password should be at least 8 characters long and contain at least one uppercase letter.",
        variant: "destructive",
        duration: 2000
      });
      return;
    }
    
    const requestOptions = {
      token: token,
      userId: userId
    };
    const body = JSON.stringify({
      password: newPassword,
      password2: confirmPassword
    });
    
    getResetPassPage(requestOptions, body)
      .then((response) => response.json())
      .then((data) => {
        if (data.status !== "Error") {
          toast({
            title: "Success",
            description: "Password Reset Successfully",
            variant: "success",
            duration: 2000
          });
          router.push("/");
        } else {
          toast({
            title: "Error!",
            description: data.error,
            variant: "destructive",
            duration: 2000
          });
        }
      })
      .catch((err: any) => {
        console.log(err);
        toast({
          title: "Error!",
          description: "Failed to reset password. Please try again.",
          variant: "destructive",
          duration: 2000
        });
      });
  };

  const handleBacktoLogin = () => {
    router.push("/");
  };
  return (
    <div className="relative">
      <div className="absolute inset-0">
        <Image src={bgImage} alt="Background" className="w-full h-full object-cover" />
      </div>
      <Toaster />

      <div className="relative z-10 flex min-h-screen">
        <div className="min-w-96 h-auto mr-28 mx-auto my-auto p-6 py-8 flex flex-col gap-4 bg-white border border-gray-400 rounded-md">
          <div className="text-3xl font-bold text-blue-950 mx-auto items-center ">Reset Password</div>
          <form>
            {!isLinkValid ? (
              <div className="text-center text-sm ">
                <span
                  onClick={handleBacktoLogin}
                  className="border border-gray-400 py-2 px-8 rounded bg-primary text-white text-sm mt-2 cursor-pointer"
                >
                  Back to Login
                </span>
              </div>
            ) : (
              <div className="flex flex-col gap-6 w-full">
                <div className="w-full ">
                  <input
                    type="password"
                    className=" border-b-primary bg-blue-50 rounded-sm focus-visible:outline-none focus-visible:border-b-2 w-full p-2 text-sm"
                    name="newPass"
                    id="newPass"
                    placeholder="Password"
                    value={newPassword}
                    onChange={(e) => setNewPassword(e.target.value)}
                  />
                </div>
                <div>
                  <input
                    type="password"
                    className=" border-b-primary bg-blue-50 rounded-sm focus-visible:outline-none focus-visible:border-b-2 w-full p-2 text-sm"
                    name="confirmPass"
                    id="confirmPass"
                    placeholder="Confirm Password"
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                  />
                </div>
                <div className="self-center w-full">
                  <button
                    onClick={resetPassword}
                    className="border border-gray-400 w-full p-2 rounded bg-primary text-white text-sm"
                  >
                    Done
                  </button>
                </div>
              </div>
            )}
          </form>
        </div>
      </div>
    </div>
  );
};

import React, { useEffect, useState } from "react";
import { getAllGroup, getSignUp } from "@/app/services/auth/signUp";
import { Data } from "../../../types/auth";
import { useToast } from "@/hooks/use-toast";
import { Button } from "../ui/button";
import { cn } from "@/lib/utils";

const SignUp = () => {
  const { toast } = useToast();
  const [email, setEmail] = useState("");
  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [password, setPassword] = useState("");
  const [groupName, setGroupName] = useState("");
  const [username, setUsername] = useState("");
  const [allGroup, setAllGroup] = useState<Data[]>([]);
  const [signupLoading, setSignupLoading] = useState(false);
  const [consentChecked, setConsentChecked] = useState(false);

  useEffect(() => {
    getAllGroup().then((response) => {
      setAllGroup(response.data);
    });
  }, []);

  const handleGroup = (value: string) => {
    setGroupName(value);
  };

  const handleSignup = (e: any) => {
    e.preventDefault();
    const namepattern = /^[A-Za-z\s]+$/;
    if (!firstName || !lastName || !email || !password || !username || !groupName) {
      toast({
        title: "Error!",
        description: "All fields are mandatory",
        variant: "destructive"
      });
      return;
    }
    const passwordRegex = /^(?=.*[A-Z]).{8,}$/;
    if (!passwordRegex.test(password)) {
      toast({
        title: "Error!",
        description: "Password should be at least 8 characters long and contain at least one uppercase letter.",
        variant: "destructive"
      });
      return;
    }
    if (!namepattern.test(firstName) || !namepattern.test(lastName)) {
      toast({
        title: "Error",
        description: "Invalid name format, Only letter are allowed",
        variant: "destructive"
      });
      return;
    }

    if (!consentChecked) {
      toast({
        title: "Error",
        description: "Please accept the privacy policy to continue",
        variant: "destructive"
      });
      return;
    }

    setSignupLoading(true);

    const raw = JSON.stringify({
      email: email.toLowerCase(),
      username: email.toLowerCase(),
      password: password,
      first_name: firstName,
      last_name: lastName,
      group: groupName
    });

    getSignUp(raw)
      .then((response) => {
        setSignupLoading(false);
        if (response.message) {
          // Clear form fields after successful registration
          setEmail("");
          setFirstName("");
          setLastName("");
          setPassword("");
          setUsername("");
          setGroupName("");
          
          toast({
            title: "Success",
            description: "We have sent you an email. Please activate your account.",
            variant: "success"
          });
        } else if (response?.error) {
          toast({
            title: "Error",
            description: response.error,
            variant: "destructive"
          });
        }
      })
      .catch(() => {
        setSignupLoading(false);
        toast({
          title: "Error",
          description: "An error occurred during registration",
          variant: "destructive"
        });
      });
  };

  return (
    <div>
      <form className="flex flex-col gap-6 justify-center" method={"POST"}>
        <div className="w-full">
          <input
            type="text"
            className=" border-b-primary bg-primary-foreground rounded-sm focus-visible:outline-none focus-visible:border-b-2 w-full p-2 text-sm"
            name="firstName"
            id="firstName"
            placeholder="FirstName"
            value={firstName}
            onChange={(e) => setFirstName(e.target.value)}
          />
        </div>
        <div className="w-full">
          <input
            type="text"
            className=" border-b-primary bg-primary-foreground rounded-sm focus-visible:outline-none focus-visible:border-b-2 w-full p-2 text-sm"
            name="lastName"
            id="lastName"
            placeholder="LastName"
            value={lastName}
            onChange={(e) => (setLastName(e.target.value), setUsername(e.target.value))}
          />
        </div>
        <div className="w-full">
          <input
            type="text"
            className=" border-b-primary bg-primary-foreground rounded-sm focus-visible:outline-none focus-visible:border-b-2 w-full p-2 text-sm"
            placeholder="Email Id"
            name="email"
            id="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
        </div>
        <div className="w-full">
          <input
            type="password"
            className=" border-b-primary bg-primary-foreground rounded-sm focus-visible:outline-none focus-visible:border-b-2 w-full p-2 text-sm"
            placeholder="Password"
            name="password"
            id="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
        </div>
        <div>
          <select
            className="w-full  text-sm bg-primary-foreground focus-visible:outline-none focus-visible:border-b-2 p-2 rounded"
            value={groupName}
            onChange={(e) => handleGroup(e.target.value)}
          >
            <option value="" disabled>
              Select group
            </option>
            {allGroup?.map((groupData) => (
              <option key={groupData.id} value={groupData.name}>
                {groupData.name}
              </option>
            ))}
          </select>
        </div>

        <div className="flex items-start gap-2">
          <input
            type="checkbox"
            id="signup-consent"
            checked={consentChecked}
            onChange={(e) => setConsentChecked(e.target.checked)}
            className="mt-1 h-4 w-4 accent-primary cursor-pointer"
          />
          <label htmlFor="signup-consent" className="text-sm text-muted-foreground cursor-pointer">
            By ticking this box, I agree that I have read the{" "}
            <a
              href="https://www.c5i.ai/privacy-notice/"
              target="_blank"
              rel="noopener noreferrer"
              className="text-primary underline hover:opacity-80"
            >
              privacy policy
            </a>
            .
          </label>
        </div>

        <div className="self-center w-full">
          <Button onClick={handleSignup} className="w-full p-2 rounded font-semibold" disabled={signupLoading || !consentChecked}>
            {signupLoading && (
              <svg
                xmlns="http://www.w3.org/2000/svg"
                width="24"
                height="24"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinecap="round"
                strokeLinejoin="round"
                className={cn("animate-spin mr-2")}
              >
                <path d="M21 12a9 9 0 1 1-6.219-8.56" />
              </svg>
            )}
            {signupLoading ? "Registering..." : "Register Now"}
          </Button>
        </div>
        {/* <div className="text-center text-sm">
          Already a User?{" "}
          <span onClick={toggleForm} className=" text-blue-500 cursor-pointer underline">
            Login
          </span>
        </div> */}
      </form>
    </div>
  );
};

export default SignUp;

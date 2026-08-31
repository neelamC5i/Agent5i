import { BASE_URL } from "@/app/services/config";
import { NextResponse } from "next/server";

export const getCheckToken = async (request: any) => {
  const body = await request;
  const response = await fetch(
    `${BASE_URL}/administration/check_token_resetpassword/${body.userId}/${body.token}`,
    {
      method: "GET",
      headers: {
        Accept: "application/json",
      },
    },
  );
  const jsonData = await response.json();
  return jsonData;
};

export const getResetPassPage = async (request: any, payload: any) => {
  const reqId = await request;
  try {
    const response = await fetch(
      `${BASE_URL}/administration/resetpassword?uid=${reqId.userId}&token=${reqId.token}`,
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: payload,
      },
    );
    const data = await response.json();
    return NextResponse.json(data);
  } catch (e) {
    console.log(e);
    return NextResponse.error();
  }
};

//for onclick forgotPassword
export const getResetPass = async (payload: any) => {
  try {
    const response = await fetch(
      `${BASE_URL}/administration/sendresetpasswordemail`,
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: payload,
      },
    );
    const data = await response.json();
    return NextResponse.json(data);
  } catch (e) {
    console.log(e);
    return NextResponse.error();
  }
};

// components/Icon.tsx

import React from "react";

const Icon: React.FC<React.HTMLAttributes<SVGElement> & { numberOfNotifications: number }> = ({
  className,
  numberOfNotifications
}) => (
  <svg className={className} viewBox="0 0 32 32" fill="currentColor" xmlns="http://www.w3.org/2000/svg">
    <g clipPath="url(#clip0_1199_830)">
      <path d="M24.9161 22.3329L23.2499 20.6666V14.2083C23.2499 10.2429 21.1316 6.92329 17.4374 6.04496V5.16663C17.4374 4.09454 16.572 3.22913 15.4999 3.22913C14.4278 3.22913 13.5624 4.09454 13.5624 5.16663V6.04496C9.8553 6.92329 7.74988 10.23 7.74988 14.2083V20.6666L6.08363 22.3329C5.26988 23.1466 5.83822 24.5416 6.9878 24.5416H23.9991C25.1616 24.5416 25.7299 23.1466 24.9161 22.3329ZM20.6666 21.9583H10.3332V14.2083C10.3332 11.005 12.2836 8.39579 15.4999 8.39579C18.7161 8.39579 20.6666 11.005 20.6666 14.2083V21.9583ZM15.4999 28.4166C16.9207 28.4166 18.0832 27.2541 18.0832 25.8333H12.9166C12.9166 27.2541 14.0661 28.4166 15.4999 28.4166Z" />
      <circle cx="24" cy="11" r="7.38462" fill="#FB1414" stroke="white" strokeWidth="1.23077" />
      <text x="24" y="12" dominantBaseline="middle" textAnchor="middle" fontSize={"10px"} fill="white">
        {numberOfNotifications}
      </text>
    </g>
    <defs>
      <clipPath id="clip0_1199_830">
        <rect width="32" height="32" fill="white" />
      </clipPath>
    </defs>
  </svg>
);

export default Icon;

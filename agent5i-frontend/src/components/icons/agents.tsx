// components/Icon.tsx

import React from "react";

const Icon: React.FC<React.HTMLAttributes<SVGElement>> = ({ className }) => (
  <svg
    className={className}
    width="17"
    height="19"
    viewBox="0 0 17 19"
    fill="none"
    xmlns="http://www.w3.org/2000/svg"
    stroke="currentColor"
  >
    <path
      d="M14.5 9.13043L9.818 13.7446C8.97408 14.5762 8.49997 15.7042 8.49997 16.8804M14.5 9.13043L16 7.65217M14.5 9.13043L16 10.6087V7.65217M14.5 9.13043L13 7.65217H16M8.49997 16.8804V18L8.50003 3.21739M8.49997 16.8804C8.49997 15.7042 8.02592 14.5762 7.182 13.7446L2.5 9.13043M2.5 9.13043L1 7.65217M2.5 9.13043L4 7.65217H1M2.5 9.13043L1 10.6087V7.65217M8.50003 3.21739V1M8.50003 3.21739H10.75L8.50003 1M8.50003 3.21739H6.25L8.50003 1"
      strokeLinecap="round"
      strokeLinejoin="round"
    />
  </svg>
);

export default Icon;

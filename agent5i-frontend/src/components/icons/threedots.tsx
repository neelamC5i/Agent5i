// components/Icon.tsx

import React from "react";

const Icon: React.FC<React.HTMLAttributes<SVGElement>> = ({ className }) => (
  <svg
    className={className}
    version='1.0'
    xmlns='http://www.w3.org/2000/svg'
    width='90.000000pt'
    height='90.000000pt'
    viewBox='0 0 90.000000 90.000000'
    preserveAspectRatio='xMidYMid meet'
  >
    <g
      transform='translate(0.000000,90.000000) scale(0.100000,-0.100000)'
      fill='#000000'
      stroke='none'
    >
      <path
        d='M406 729 c-54 -42 -23 -124 45 -117 69 7 89 92 28 123 -36 19 -41 19
    -73 -6z'
      />
      <path
        d='M396 501 c-25 -27 -18 -79 15 -103 36 -27 76 -15 97 28 15 32 15 36
    -5 62 -26 35 -81 42 -107 13z'
      />
      <path
        d='M400 280 c-41 -41 -12 -120 45 -120 31 0 75 41 75 70 0 29 -44 70
    -75 70 -14 0 -34 -9 -45 -20z'
      />
    </g>
  </svg>
);

export default Icon;

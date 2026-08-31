import { useState } from "react";

const ImageModal = ({ src, alt, onClose }:any) => (
  <div className="fixed inset-0  bg-opacity-75 flex justify-center items-center z-50">
    <div className="relative">
      <button onClick={onClose} className="absolute top-2 right-2 text-white text-2xl">✖</button>
      <img src={src} alt={alt} className="max-w-full max-h-screen rounded-lg" />
    </div>
  </div>
);

const ImageWithModal = ({ src, alt }:any) => {
  const [isOpen, setIsOpen] = useState(false);

  return (
    <div className="cursor-pointer">
      <img
        src={src}
        alt={alt}
        className="w-full h-auto border border-gray-300 rounded-md hover:opacity-50"
        onClick={() => setIsOpen(true)}
      />
      {isOpen && <ImageModal src={src} alt={alt} onClose={() => setIsOpen(false)} />}
    </div>
  );
};



export default ImageWithModal;

import React from 'react';

export default function RBIBrain() {
  return (
    <div className="fixed inset-0 pt-[72px]">
      <iframe
        src="http://localhost:5174"
        title="RBI Portal"
        className="w-full h-full border-0"
        allow="same-origin"
      />
    </div>
  );
}

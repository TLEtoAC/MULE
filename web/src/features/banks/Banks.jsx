import React from 'react';

export default function Banks() {
  return (
    <div className="fixed inset-0 pt-[72px]">
      <iframe
        src="http://localhost:5175"
        title="Bank Portal"
        className="w-full h-full border-0"
        allow="same-origin"
      />
    </div>
  );
}

export default function Folder() {
  return (
    <svg className="folder" viewBox="0 0 184 132" fill="none" aria-hidden="true">
      <defs>
        <linearGradient id="back" x2=".7" y2="1">
          <stop stopColor="#83b2ff"/><stop offset="1" stopColor="#2444e3"/>
        </linearGradient>
        <linearGradient id="front" x1=".1" y1="0" x2=".24" y2="1">
          <stop stopColor="#86b1ff"/><stop offset=".45" stopColor="#527fff"/><stop offset="1" stopColor="#3055eb"/>
        </linearGradient>
        <linearGradient id="paper" x2="0" y2="1">
          <stop stopColor="#fff"/><stop offset="1" stopColor="#dde8ff"/>
        </linearGradient>
      </defs>
      <path d="M33 43Q33 34 42 34H72L82 44H142Q151 44 151 53V107H36Z" fill="url(#back)" />
      <g className="paper">
        <g transform="rotate(-14 85 62)">
          <rect x="47" y="21" width="70" height="86" rx="7" fill="url(#paper)" stroke="#b8ccff"/>
          <path d="M58 35h28m-28 8h46m-46 8h40" stroke="#9eb9f6" strokeWidth="3" strokeLinecap="round"/>
        </g>
        <g transform="rotate(11 104 64)">
          <rect x="75" y="12" width="66" height="86" rx="7" fill="url(#paper)" stroke="#b8ccff"/>
          <path d="M86 25h19m-19 7h42m-42 7h37" stroke="#b8ccff" strokeWidth="3" strokeLinecap="round"/>
          <path d="M88 61v-8m9 8V48m9 13V51m9 10V44" stroke="#638dfe" strokeWidth="5"/>
        </g>
      </g>
      <path d="M28 65Q27 58 36 58H81Q85 58 89 55L96 50Q99 48 104 48H149Q158 48 156 58L148 108Q147 116 138 116H47Q38 116 37 108Z" fill="url(#front)" stroke="#9bbbff" strokeWidth="1.5"/>
      <path d="M91 96V73m-10 10 10-10 10 10" stroke="white" strokeWidth="4.5" strokeLinecap="round" strokeLinejoin="round"/>
      <path d="M21 31q1 10 10 11-9 1-10 11-1-10-10-11 9-1 10-11M161 17q1 7 7 8-6 1-7 8-1-7-7-8 6-1 7-8" fill="#6e92ff"/>
    </svg>
  );
}

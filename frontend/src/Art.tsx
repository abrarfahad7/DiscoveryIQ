import { useId } from "react";
import type { Movie } from "./api";

// Original screen-print landscapes. No poster service or image tracking.
const colors = [
  ["#152647", "#485686", "#f79d64", "#ffde8a"],
  ["#296177", "#85b8bc", "#ffe8ba", "#fff6da"],
  ["#25194f", "#7650a8", "#fc8190", "#ffe4a6"],
  ["#123d39", "#4a946f", "#f6ca65", "#fff2b4"],
  ["#122041", "#355baa", "#f55643", "#ffbf55"],
  ["#133142", "#1d8a91", "#71dbc2", "#fbf2cb"],
  ["#321f31", "#924344", "#ef8542", "#ffdf90"],
  ["#28243f", "#885875", "#f4a9a3", "#ffdcac"],
];
const editions: Record<number, number> = {
  3114: 0,
  1265: 1,
  588: 2,
  2355: 3,
  1270: 4,
  1196: 5,
  2571: 6,
  260: 7,
};

function Rocket() {
  return (
    <g transform="translate(330 123) rotate(39)">
      <path fill="#ffb340" d="M-13 60 Q-18 107 0 182 Q17 103 13 60Z" />
      <path fill="#fff0ad" d="M-9 60 Q-9 93 0 132 Q10 89 9 60Z" />
      <path
        fill="#dc402b"
        d="M-21 5Q-53 20 -50 72L-19 49H19L50 72Q52 20 21 5Z"
      />
      <path fill="#fff1c8" d="M0-88 Q-46-37 -19 55H19Q46-37 0-88Z" />
      <path
        fill="#ed5637"
        d="M0-88Q-15-71-21-48H21Q15-71 0-88M-22 43H22L18 57H-18Z"
      />
      <path fill="#9e4c42" opacity=".3" d="M0-88Q19-24 6 55H19Q46-37 0-88" />
      <circle cy="-15" r="18" fill="#1b3045" stroke="#d5945b" strokeWidth="4" />
      <path
        d="M-10-14Q-8-25 3-25"
        fill="none"
        stroke="#96d9dc"
        strokeWidth="4"
      />
      <path d="M-17 57H17L13 66H-13Z" fill="#25273a" />
    </g>
  );
}

export function Art({ movie, wide = false }: { movie: Movie; wide?: boolean }) {
  const key = useId();
  const scene =
    editions[movie.id] ??
    (movie.genres.includes("Sci-Fi")
      ? 5
      : movie.genres.includes("Thriller")
        ? 6
        : movie.genres.includes("Adventure")
          ? 7
          : movie.genres.includes("Romance")
            ? 3
            : movie.id % 8);
  const palette =
    editions[movie.id] ?? (movie.id * 31 + movie.title.length) % 8;
  const [ink, mid, light, sun] = colors[palette];
  const x = wide ? 310 : 250;
  const seed = movie.id;
  const url = (name: string) => "url(#" + key + name + ")";
  return (
    <svg
      aria-hidden="true"
      className="art"
      viewBox={wide ? "0 0 500 320" : "127 0 246 320"}
      preserveAspectRatio="xMidYMid slice"
    >
      <defs>
        <linearGradient id={key + "sky"} x2="0" y2="1">
          <stop stopColor={ink} />
          <stop offset=".48" stopColor={mid} />
          <stop offset=".81" stopColor={light} />
        </linearGradient>
        <linearGradient id={key + "sun"} x2=".2" y2="1">
          <stop stopColor={sun} />
          <stop offset="1" stopColor={light} />
        </linearGradient>
      </defs>
      <path fill={url("sky")} d="M0 0H500V320H0Z" />
      {Array.from({ length: 58 }, (_, i) => (
        <circle
          key={i}
          cx={(i * 137 + seed) % 500}
          cy={(i * i * 13 + seed) % 190}
          r={i % 6 === 0 ? 1.3 : 0.6}
          fill="#fff5d1"
          opacity=".8"
        />
      ))}
      {[155, 203, 292, 338, 422].map((a, i) => (
        <path
          key={i}
          fill={sun}
          transform={
            "translate(" + a + " " + (26 + ((seed + i * 37) % 99)) + ")"
          }
          d="M0 -6L1 -1L5 0L1 1L0 6L-1 1L-5 0L-1-1Z"
        />
      ))}
      <circle
        cx={x - 12}
        cy={scene === 0 ? 164 : 134}
        r={wide ? 95 : 73}
        fill={url("sun")}
      />
      {scene === 0 && (
        <>
          <g transform={wide ? "translate(0 0)" : "translate(-82 12)"}>
            <Rocket />
            <g transform="translate(181 86) rotate(-21)">
              <circle r="24" fill="#f48e54" />
              <ellipse
                rx="45"
                ry="8"
                stroke={sun}
                strokeWidth="3"
                fill="none"
              />
            </g>
          </g>
        </>
      )}
      {scene === 1 && (
        <g transform={"translate(" + x + " 130)"}>
          <circle r="65" fill="none" stroke={ink} strokeWidth="4" />
          {Array.from({ length: 12 }, (_, i) => (
            <path
              key={i}
              transform={"rotate(" + i * 30 + ")"}
              d="M0-60V-50"
              stroke={ink}
              strokeWidth="3"
            />
          ))}
          <path
            d="M-30-16L0 0L16-45"
            stroke={ink}
            strokeWidth="5"
            fill="none"
          />
        </g>
      )}
      {scene === 2 &&
        [x - 74, x + 70, x].map((a, i) => (
          <g
            key={a}
            transform={"translate(" + a + " " + (i === 2 ? 115 : 164) + ")"}
          >
            <path
              fill={ink}
              d="M-23 120V45Q-42 16 0 0Q42 16 23 45V120ZM-2 3L0-26L2 3"
            />
            <path fill={light} d="M-7 100V66Q0 50 7 66V100" />
          </g>
        ))}
      {scene === 3 && (
        <g transform={"translate(" + x + " 161) rotate(-20)"}>
          <path
            fill={ink}
            d="M-6 10Q-138 -122 -43-92Q-8-80 0-19Q32-115 77-94Q105-61 24-3Q75 2 38 36Q14 51 0 9Q-30 68-54 25Q-63 0-6 10"
          />
          <path fill={light} d="M-12-16Q-93-92 -46-80ZM13-17Q80-102 60-64Z" />
        </g>
      )}
      {scene === 4 && (
        <path
          fill="#fff8d6"
          d="M316 0L195 144L249 134L187 252L309 103L249 115Z"
        />
      )}
      {scene === 5 && (
        <ellipse
          cx={x - 12}
          cy="134"
          rx="125"
          ry="17"
          transform={"rotate(-25 " + x + " 134)"}
          fill="none"
          stroke={sun}
          strokeWidth="6"
        />
      )}
      {scene === 6 && (
        <g fill={ink}>
          {Array.from({ length: 32 }, (_, i) => (
            <rect
              key={i}
              x={i * 16}
              y={95 + ((i * 67 + seed) % 115)}
              width={15}
              height="220"
            />
          ))}
          {Array.from({ length: 40 }, (_, i) => (
            <path
              key={i}
              d={"M" + (140 + i * 5) + " 0v" + (40 + ((i * 37) % 177))}
              stroke={sun}
              opacity=".5"
            />
          ))}
        </g>
      )}
      {scene === 7 && (
        <path
          fill={ink}
          d="M154 166L225 141L179 78L207 87L258 133L325 127L344 137L259 157L220 216L207 218L221 161Z"
        />
      )}
      <path
        fill={mid}
        opacity=".8"
        d="M0 240L108 182L183 235L223 206L278 255L365 199L399 231L500 176V320H0Z"
      />
      <path
        fill={ink}
        d="M0 211L112 245L173 215L258 271L315 238L359 249L485 182L500 220V320H0Z"
      />
      {scene === 0 && (
        <path
          fill={ink}
          d="M380 246L409 193L414 133L418 132L421 151L444 152L450 203L478 221V290Z"
        />
      )}
      <path
        fill="#0e1929"
        opacity=".8"
        d="M0 315Q80 214 224 283T500 232V320H0Z"
      />
      <path
        fill={light}
        opacity=".85"
        d="M243 320Q316 297 262 285Q225 273 277 269Q239 274 269 280Q334 293 315 320"
      />
    </svg>
  );
}

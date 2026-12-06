<template>
  <div class="race-track" aria-hidden="true">
    <svg
      class="race-track__svg"
      viewBox="0 0 680 320"
      preserveAspectRatio="xMidYMax slice"
      focusable="false"
    >
      <defs>
        <linearGradient id="auth-race-lane" x1="0" y1="0" x2="1" y2="0">
          <stop offset="0" stop-color="#7dd3fc" stop-opacity="0" />
          <stop offset="0.45" stop-color="#7dd3fc" stop-opacity="0.42" />
          <stop offset="1" stop-color="#14b8a6" stop-opacity="0" />
        </linearGradient>
        <linearGradient id="auth-race-stand" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stop-color="#7dd3fc" stop-opacity="0.16" />
          <stop offset="1" stop-color="#14304a" stop-opacity="0" />
        </linearGradient>
      </defs>

      <g class="race-track__stands" fill="url(#auth-race-stand)">
        <path d="M64 226h150l-16-28H84z" />
        <path d="M232 218h170l-22-34H254z" />
        <path d="M420 222h148l-18-30H438z" />
      </g>

      <g class="race-track__course" fill="none" stroke="#7dd3fc">
        <path d="M-40 266C150 218 450 218 720 260" stroke-opacity="0.24" stroke-width="1" />
        <path d="M-40 286C170 238 460 238 720 280" stroke-opacity="0.18" stroke-width="1" />
        <path d="M-40 306C190 258 480 258 720 300" stroke-opacity="0.12" stroke-width="1" />
        <path d="M-20 276H700" stroke-opacity="0.18" stroke-width="2" />
        <path d="M30 268v18M110 268v18M190 268v18M270 268v18M350 268v18M430 268v18M510 268v18M590 268v18M670 268v18" stroke-opacity="0.14" stroke-width="2" />
      </g>

      <g class="race-track__finish" opacity="0.55">
        <path d="M570 178v108" fill="none" stroke="#e0f2fe" stroke-opacity="0.38" stroke-width="2" />
        <rect x="560" y="178" width="20" height="8" fill="#e0f2fe" opacity="0.7" />
        <rect x="560" y="186" width="10" height="8" fill="#14304a" opacity="0.75" />
        <rect x="570" y="186" width="10" height="8" fill="#e0f2fe" opacity="0.7" />
        <rect x="560" y="194" width="10" height="8" fill="#e0f2fe" opacity="0.7" />
        <rect x="570" y="194" width="10" height="8" fill="#14304a" opacity="0.75" />
      </g>

      <g class="race-track__streaks" fill="none" stroke="#7dd3fc" stroke-linecap="round" stroke-width="2">
        <path d="M124 236h84" opacity="0.34" />
        <path d="M196 254h58" opacity="0.26" />
        <path d="M98 272h96" opacity="0.3" />
        <path d="M248 224h52" opacity="0.2" />
      </g>

      <ellipse class="race-track__glow" cx="450" cy="286" rx="126" ry="14" fill="#22d3ee" opacity="0.08" />
    </svg>

    <div class="race-track__runner">
      <div class="race-track__horse" />
    </div>
  </div>
</template>

<style scoped>
.race-track {
  position: absolute;
  inset: 0;
  z-index: 0;
  overflow: hidden;
  pointer-events: none;
}

.race-track::after {
  position: absolute;
  inset: 0;
  z-index: 1;
  background: linear-gradient(180deg, transparent 58%, rgba(20, 48, 74, 0.1) 80%, rgba(20, 48, 74, 0.38) 100%);
  content: "";
}

.race-track__svg {
  position: absolute;
  right: 0;
  bottom: 0;
  z-index: 0;
  width: 100%;
  height: 44%;
  min-height: 220px;
}

.race-track__course {
  opacity: 0.82;
}

.race-track__stands {
  opacity: 0.7;
}

.race-track__streaks {
  animation: race-streaks 3.4s ease-in-out infinite alternate;
}

.race-track__glow {
  animation: race-glow 1.6s ease-in-out infinite;
}

.race-track__runner {
  position: absolute;
  bottom: -2%;
  left: 100%;
  z-index: 2;
  width: clamp(260px, 50%, 460px);
  opacity: 0.92;
  transform-origin: 50% 100%;
  animation: race-run 10s linear -6.2s infinite;
}

.race-track__horse {
  width: 100%;
  aspect-ratio: 424 / 264;
  background-image: url('../../assets/auth/jockey-horse-sprite-smooth.webp');
  background-position: 0 50%;
  background-repeat: no-repeat;
  background-size: 800% 100%;
  filter: drop-shadow(0 0 14px rgba(34, 211, 238, 0.12));
  animation: race-gallop 0.96s steps(1, end) infinite;
}

@keyframes race-streaks {
  from {
    opacity: 0.35;
    transform: translate3d(0, 0, 0);
  }

  to {
    opacity: 0.8;
    transform: translate3d(42px, 0, 0);
  }
}

@keyframes race-glow {
  0%,
  100% {
    opacity: 0.06;
  }

  50% {
    opacity: 0.13;
  }
}

@keyframes race-run {
  0% {
    opacity: 0.95;
    transform: translate3d(0, 0, 0) scale(1);
  }

  35% {
    opacity: 0.88;
    transform: translate3d(-90%, 0, 0) scale(0.94);
  }

  70% {
    opacity: 0.72;
    transform: translate3d(-180%, 0, 0) scale(0.78);
  }

  100% {
    opacity: 0.5;
    transform: translate3d(-260%, 0, 0) scale(0.62);
  }
}

@keyframes race-gallop {
  0%,
  12.49% {
    background-position: 0 50%;
  }

  12.5%,
  24.99% {
    background-position: 14.2857% 50%;
  }

  25%,
  37.49% {
    background-position: 28.5714% 50%;
  }

  37.5%,
  49.99% {
    background-position: 42.8571% 50%;
  }

  50%,
  62.49% {
    background-position: 57.1429% 50%;
  }

  62.5%,
  74.99% {
    background-position: 71.4286% 50%;
  }

  75%,
  87.49% {
    background-position: 85.7143% 50%;
  }

  87.5%,
  100% {
    background-position: 100% 50%;
  }
}

@media (max-width: 960px) {
  .race-track {
    opacity: 0.45;
  }

  .race-track__svg {
    height: 52%;
    min-height: 180px;
  }

  .race-track__runner,
  .race-track__streaks,
  .race-track__glow {
    display: none;
  }
}

@media (prefers-reduced-motion: reduce) {
  .race-track__streaks,
  .race-track__glow,
  .race-track__runner,
  .race-track__horse {
    animation: none;
  }

  .race-track__runner {
    right: 6%;
    left: auto;
    transform: none;
  }

  .race-track__horse {
    background-position: 0 50%;
  }
}
</style>

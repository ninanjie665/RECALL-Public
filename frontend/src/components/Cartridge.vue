<script setup lang="ts">
import { useId } from 'vue'
import { Cpu, CodeXml, Sigma, FileText, Cog } from 'lucide-vue-next'
const panels: Record<number, any> = {
  4: Cpu,
  5: CodeXml,
  6: Sigma,
  7: FileText,
  8: Cog,
}
defineProps<{ variant?: number; diagram?: boolean }>()
const uid = 'item' + useId()
</script>
<template>
  <svg
    viewBox="0 0 660 550"
    class="device"
    xmlns="http://www.w3.org/2000/svg"
    role="img"
    aria-label="知识与记忆卡片的分层示意图"
  >
    <defs>
      <pattern
        :id="uid + 'h'"
        patternUnits="userSpaceOnUse"
        width="5"
        height="5"
        patternTransform="rotate(35)"
      >
        <path d="M0 0V5" stroke="#43473c" stroke-width="1" />
      </pattern>
      <pattern
        :id="uid + 'dots'"
        patternUnits="userSpaceOnUse"
        width="6"
        height="6"
      >
        <circle cx="2" cy="2" r=".9" fill="#55584f" />
      </pattern>
      <path :id="uid + 'p'" d="M0 12 12 0H305L322 17V204L310 216H17L0 199Z" />
      <g
        :id="uid + 'sheet'"
        stroke="#343731"
        stroke-width="1.5"
        stroke-linejoin="round"
      >
        <path
          d="M0 199 17 216H310L322 204V212L310 224H17L0 207Z"
          fill="#cdd1c8"
        />
        <path d="M310 216 322 204V212L310 224ZM17 216V224" fill="#818578" />
        <use :href="'#' + uid + 'p'" fill="currentColor" />
      </g>
    </defs>
    <g stroke="#939789" stroke-width="1" fill="none" opacity=".6">
      <ellipse
        cx="321"
        cy="280"
        rx="311"
        ry="127"
        transform="rotate(-18 321 280)"
        stroke-dasharray="5 5"
      />
      <path
        d="M37 335 523 64M105 474 600 194M205 45 601 271M39 219 527 498"
        stroke-dasharray="3 6"
      />
      <path
        d="M87 184V376M579 159V330M292 295V506M376 15V196"
        stroke-dasharray="4 4"
      />
    </g>
    <g transform="matrix(.91 -.51 .94 .53 83 372)">
      <use
        :href="'#' + uid + 'p'"
        transform="translate(2 36)"
        :fill="'url(#' + uid + 'h)'"
        opacity=".7"
      />
    </g>
    <g
      transform="matrix(.91 -.51 .94 .53 83 346)"
      stroke="#272a23"
      stroke-width="1.6"
      stroke-linejoin="round"
    >
      <path
        d="M0 199 17 216H310L322 204V248L310 260H17L0 243Z"
        fill="#44473e"
      />
      <path d="M0 199 17 216V260L0 243Z" fill="#65695f" />
      <path d="M310 216 322 204V248L310 260Z" fill="#11140f" />
      <path
        d="M0 210 17 227H310L322 215M0 233 17 250H310L322 238"
        fill="none"
        stroke="#11140f"
      />
      <use :href="'#' + uid + 'p'" fill="#888d80" />
      <use
        :href="'#' + uid + 'p'"
        transform="translate(14 10) scale(.91)"
        fill="#242620"
      />
    </g>
    <g transform="matrix(.91 -.51 0 1 301.51 451.65)">
      <rect
        width="272"
        height="30"
        fill="#363831"
        stroke="#191b16"
        stroke-width="2"
      />
      <path
        v-for="i in 21"
        :key="i"
        :d="'M' + (i * 5 + 151) + ' 6v18'"
        stroke="#171914"
        stroke-width="3"
      />
      <rect x="10" y="6" width="65" height="18" fill="#151712" />
      <rect
        v-for="i in 5"
        :key="i"
        :x="4 + i * 11"
        y="11"
        width="6"
        height="8"
        fill="var(--ef-signal)"
      />
      <path d="M98 8h24v14H98z" fill="#bfc2b7" />
      <circle cx="138" cy="15" r="4" fill="#151612" />
    </g>
    <g transform="matrix(.94 .53 0 1 83 347)">
      <path
        d="M0 0H199V38H0Z"
        stroke="#171915"
        stroke-width="1.6"
        fill="#afb2a8"
      />
      <path d="M8 7H145V29H8Z" fill="#f2f3ed" stroke="#474b41" />
      <path
        v-for="n in 6"
        :key="n"
        :d="'M' + (n * 5 + 151) + ' 8v21'"
        stroke="#33352f"
        stroke-width="2.8"
      />
      <text
        x="18"
        y="23"
        fill="#22251e"
        font-size="15"
        font-weight="800"
        letter-spacing="2"
      >
        RE:CALL
      </text>
    </g>
    <g
      v-for="(y, i) in [327, 311, 295, 279]"
      :key="y"
      :transform="'matrix(.91 -.51 .94 .53 83 ' + y + ')'"
      :style="{ color: i === 3 ? '#343831' : '#fbfcf6' }"
    >
      <use :href="'#' + uid + 'sheet'" />
      <path d="M25 198H300M22 16H300" stroke="#a2a598" fill="none" />
    </g>
    <g class="module-middle">
      <g transform="matrix(.91 -.51 .94 .53 83 253)" color="var(--ef-signal)">
        <use :href="'#' + uid + 'sheet'" />
        <path d="M14 19H308V192H14Z" fill="none" stroke="#30332c" />
        <path
          d="M27 183H171L183 171H280"
          fill="none"
          stroke="#30332c"
          stroke-width="2"
        />
      </g>
    </g>
    <g class="module-cover">
      <g transform="matrix(.91 -.51 .94 .53 83 211)">
        <use :href="'#' + uid + 'sheet'" color="#fefefb" />
        <path
          d="M12 24 24 12H296L309 25V192L298 203H25L12 190Z"
          fill="#f3f4ed"
          stroke="#363933"
          stroke-width="1"
        />
        <path
          d="M205 12H296L309 25V192L298 203H205Z"
          :fill="'url(#' + uid + 'dots)'"
        />
        <path
          d="M25 35H177M25 46H146M25 57H122M25 168H192M25 178H160M25 188H138"
          stroke="#898d82"
          stroke-width="3"
        />
        <path d="M226 23H297V48H226Z" fill="#191b17" />
        <path
          v-for="n in 6"
          :key="n"
          :d="'M' + (n * 10 + 222) + ' 27l-5 17'"
          stroke="#f3f4ee"
          stroke-width="4"
        />
        <g
          v-if="variant === 2"
          stroke="#272923"
          stroke-width="6"
          fill="var(--ef-signal)"
        >
          <path d="M94 111 161 52 227 111 161 162Z M94 111H227" />
          <circle
            v-for="c in [
              [94, 111],
              [161, 52],
              [227, 111],
              [161, 162],
            ]"
            :cx="c[0]"
            :cy="c[1]"
            r="17"
          />
        </g>
        <g
          v-else-if="variant === 3"
          fill="#282a24"
          stroke="#f3f4ed"
          stroke-width="3"
        >
          <rect
            v-for="i in 3"
            :key="i"
            x="100"
            :y="i * 35 + 12"
            width="120"
            height="34"
          />
          <path
            d="M115 63h20m-20 35h20m-20 35h20"
            stroke="var(--ef-signal)"
            stroke-width="6"
          />
        </g>
        <g
          v-else-if="variant && panels[variant]"
          transform="translate(161 106)"
        >
          <rect
            x="-68"
            y="-54"
            width="136"
            height="108"
            fill="var(--ef-signal)"
            stroke="#282a24"
            stroke-width="3"
          />
          <component
            :is="panels[variant]"
            x="-47"
            y="-47"
            :size="94"
            color="#282a24"
            :stroke-width="2.2"
          />
        </g>
        <g v-else>
          <path d="M78 95H244V137H78Z" fill="var(--ef-signal)" />
          <text
            x="61"
            y="124"
            font-weight="900"
            font-size="44"
            font-stretch="125%"
            letter-spacing="-1.5"
            fill="#23261f"
          >
            RE:CALL
          </text>
          <path d="M49 80H261M50 145H261" stroke="#242621" stroke-width="1" />
        </g>
        <path d="M283 176H299V192H283Z" fill="#282b25" />
      </g>
    </g>
    <g
      v-if="diagram"
      class="assembly-guides"
      fill="none"
      stroke="currentColor"
      stroke-width="1.5"
      aria-hidden="true"
    >
      <path d="M187 160 132 105H22M470 400l57 57h111" />
      <path
        d="M21 101v8m617 344v8M14 316h16m-8-8v16M638 184v16m-8-8h16"
        stroke-width="2"
      />
      <path d="M79 373 295 496M307 496 579 344" stroke-dasharray="9 5" />
      <g fill="currentColor">
        <circle cx="187" cy="160" r="4" />
        <circle cx="470" cy="400" r="4" />
      </g>
      <path d="M21 92h49m519 378h49" stroke-width="6" stroke-dasharray="2 5" />
    </g>
    <g v-if="!variant" fill="#33362e" font-size="13" font-weight="650">
      <path
        d="M171 163 130 122H26M499 197 546 150H647M239 399 167 445H45"
        stroke="#55584f"
        stroke-width="1.3"
        fill="none"
      />
      <circle
        v-for="p in [
          [171, 163],
          [499, 197],
          [239, 399],
        ]"
        :key="p[0]"
        :cx="p[0]"
        :cy="p[1]"
        r="4"
        stroke="#f9faf5"
        stroke-width="1.5"
      />
      <text x="27" y="111">记忆卡片</text>
      <text x="647" y="139" text-anchor="end">重点知识</text>
      <text x="46" y="434">科目题库</text>
    </g>
  </svg>
</template>

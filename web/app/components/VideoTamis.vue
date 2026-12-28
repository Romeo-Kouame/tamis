<script setup lang="ts">
/* Soixante secondes de vraie démo, sans son. Rien ne se charge avant le clic : ni la vidéo, ni son lecteur. */
import { Play } from '@lucide/vue'

const { t } = useLangue()
const lance = ref(false), souci = ref(false), video = useTemplateRef('video')
async function lire() {
  lance.value = true
  await nextTick()
  const piste = video.value!.addTextTrack('captions', t('Sous-titres'), t('fr'))
  for (const [debut, fin, texte] of SCENES) piste.addCue(new VTTCue(debut, fin, t(texte)))
  piste.mode = 'showing'
  video.value!.focus()
  // Lecture refusée par le navigateur : les commandes de la vidéo restent là.
  await video.value!.play().catch(() => {})
}
</script>

<template>
  <figure class="video">
    <div class="ecran">
      <video v-if="lance" ref="video" src="/tamis-60s.mp4" poster="/tamis-60s.webp" width="1280" height="720" controls playsinline muted tabindex="0" aria-label="Tamis en 60 secondes" @error="souci = true" />
      <button v-else type="button" aria-label="Lire la vidéo : Tamis en 60 secondes" @click="lire">
        <img src="/tamis-60s.webp" width="1280" height="720" alt="" loading="lazy" decoding="async">
        <span class="jouer"><Play :size="34" :stroke-width="2" fill="currentColor" aria-hidden="true" /></span>
      </button>
    </div>
    <p v-if="souci" class="avis attente">La vidéo n'a pas pu se charger. La démo montre la même chose, à votre rythme.</p>
    <figcaption>
      <p class="petit muet">Une vraie capture de la démo, sans son, 3 Mo. Les données sont fictives.</p>
      <details><summary>Lire ce que montre la vidéo</summary><ol><li v-for="[debut, , texte] in SCENES" :key="debut">{{ t(texte) }}</li></ol></details>
    </figcaption>
  </figure>
</template>

<style scoped>
.video { display: grid; gap: 14px; margin: 0; }
.ecran { position: relative; overflow: clip; aspect-ratio: 16 / 9; border-radius: 20px; background: #14173a; box-shadow: 0 30px 60px -36px #05071acc; }
:is(video, img) { display: block; width: 100%; height: 100%; object-fit: cover; }
.ecran button { position: absolute; inset: 0; width: 100%; padding: 0; border: 0; background: none; cursor: pointer; }
.jouer { position: absolute; inset: 0; display: grid; place-items: center; width: 92px; height: 92px; margin: auto; padding-left: 6px; border-radius: 50%; background: var(--citron); color: var(--sur-citron); box-shadow: 0 6px 0 #a4ba2c, 0 20px 40px -12px #05071a; transition: transform .2s var(--sortie), box-shadow .2s; }
button:hover .jouer { transform: translateY(2px); box-shadow: 0 4px 0 #a4ba2c, 0 16px 30px -12px #05071a; }
button:active .jouer { transform: translateY(6px); box-shadow: 0 0 0 #a4ba2c; }
video::cue { background: #05071ad9; color: #fff; font-size: 1.05em; }
figcaption { display: grid; gap: 6px; }
figcaption p { text-align: left; }
ol { display: grid; gap: 6px; margin: 10px 0 0; padding-left: 22px; }
summary { min-height: 44px; padding-block: 10px; }
@media (max-width: 600px) { .ecran { border-radius: 14px; } .jouer { width: 68px; height: 68px; } }
</style>

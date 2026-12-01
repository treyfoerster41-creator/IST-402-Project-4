<script setup>
defineProps({text:String});
// Render only text and bold spans; provider output never becomes executable HTML.
const parts = line => line.split(/(\*\*[^*]+\*\*)/g).map(value => ({bold:value.startsWith('**') && value.endsWith('**'),value}));
</script>
<template><div class="answer-text"><p v-for="(line,i) in (text || '').split('\n').filter(l=>l.trim())" :key="i"><template v-for="(part,j) in parts(line)" :key="j"><strong v-if="part.bold">{{part.value.slice(2,-2)}}</strong><template v-else>{{part.value}}</template></template></p></div></template>

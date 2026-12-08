/* PostHog — 방문자 행동 분석(페이지뷰·클릭·세션 리플레이·퍼널)
 * POSTHOG_KEY에 PostHog 프로젝트 키(phc_…)를 넣으면 켜집니다. 비어 있으면 아무것도 하지 않습니다.
 * 이 키는 브라우저에 공개되는 용도라 저장소에 넣어도 됩니다(개인 API 키 phx_…는 절대 넣지 마세요).
 * 운영 주소에서만 켜고, 내 컴퓨터·Vercel 미리보기(개발용)에서는 꺼 둡니다.
 * 사이트 코드는 window.track('이벤트', {속성})으로 직접 이벤트를 남깁니다. */
(function () {
  var POSTHOG_KEY = '';                          // 예: 'phc_xxxxxxxx'
  var POSTHOG_HOST = 'https://us.i.posthog.com'; // EU 지역으로 만들었으면 'https://eu.i.posthog.com'
  var PROD_HOSTS = ['fsrkim-byte.github.io', 'seoul-academy-map.vercel.app', 'seoul-academy-map-jaekeun1.vercel.app', 'seoul-academy-map-git-main-jaekeun1.vercel.app'];
  var on = !!POSTHOG_KEY && location.protocol === 'https:' && PROD_HOSTS.indexOf(location.hostname) >= 0;
  window.track = function (ev, props) { if (on && window.posthog) try { window.posthog.capture(ev, props); } catch (e) {} };
  if (!on) return;
  // PostHog 공식 HTML 스니펫(posthog-js). 실제 SDK는 비동기로 받고, 그 전 호출은 쌓아 두었다가 보냅니다
  !function(t,e){var o,n,p,r;e.__SV||(window.posthog=e,e._i=[],e.init=function(i,s,a){function g(t,e){var o=e.split(".");2==o.length&&(t=t[o[0]],e=o[1]),t[e]=function(){t.push([e].concat(Array.prototype.slice.call(arguments,0)))}}(p=t.createElement("script")).type="text/javascript",p.crossOrigin="anonymous",p.async=!0,p.src=s.api_host.replace(".i.posthog.com","-assets.i.posthog.com")+"/static/array.js",(r=t.getElementsByTagName("script")[0]).parentNode.insertBefore(p,r);var u=e;for(void 0!==a?u=e[a]=[]:a="posthog",u.people=u.people||[],Object.defineProperty(u,"toString",{configurable:!0,enumerable:!0,writable:!0,value:function(t){var e="posthog";return"posthog"!==a&&(e+="."+a),t||(e+=" (stub)"),e}}),Object.defineProperty(u.people,"toString",{configurable:!0,enumerable:!0,writable:!0,value:function(){return u.toString(1)+".people (stub)"}}),o="init capture register register_once register_for_session unregister unregister_for_session getFeatureFlag getFeatureFlagResult isFeatureEnabled reloadFeatureFlags updateEarlyAccessFeatureEnrollment getEarlyAccessFeatures on onFeatureFlags onSessionId getSurveys getActiveMatchingSurveys renderSurvey canRenderSurvey getNextSurveyStep identify setPersonProperties group resetGroups setPersonPropertiesForFlags resetPersonPropertiesForFlags setGroupPropertiesForFlags resetGroupPropertiesForFlags reset get_distinct_id getGroups get_session_id get_session_replay_url alias set_config startSessionRecording stopSessionRecording sessionRecordingStarted captureException loadToolbar get_property getSessionProperty createPersonProfile opt_in_capturing opt_out_capturing has_opted_in_capturing has_opted_out_capturing clear_opt_in_out_capturing debug".split(" "),n=0;n<o.length;n++)g(u,o[n]);e._i.push([i,s,a])},e.__SV=1)}(document,window.posthog||[]);
  window.posthog.init(POSTHOG_KEY, {
    api_host: POSTHOG_HOST,
    defaults: '2026-05-30',
    person_profiles: 'identified_only',   // 로그인이 없으니 익명 방문자로만 집계(비용·개인정보 최소화)
    session_recording: { maskAllInputs: true, maskTextSelector: '.pr-mask' }  // 리플레이에서 입력값(닉네임·전화번호·리뷰 등)은 가림
  });
})();

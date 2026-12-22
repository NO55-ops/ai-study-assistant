// jsdom 16 (shipped with react-scripts 5) does not expose TextEncoder or
// TextDecoder, but react-router v7 reads TextEncoder while its module loads.
// Node's implementations are API-compatible, so expose them for Jest only.
const { TextEncoder, TextDecoder } = require('util');

if (typeof global.TextEncoder === 'undefined') {
  global.TextEncoder = TextEncoder;
}

if (typeof global.TextDecoder === 'undefined') {
  global.TextDecoder = TextDecoder;
}

// React 18 only enables act() support when the environment opts in.
global.IS_REACT_ACT_ENVIRONMENT = true;

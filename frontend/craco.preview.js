// TEMPORARY local preview config for this cloud workspace only.
// It wraps the real craco config and adds this VM's preview hostname to the dev
// server allow list. It is not used by builds, deploys or the Vercel preview.
const base = require('./craco.config.js');

const previewHost = process.env.PREVIEW_HOST;
const baseDevServer = base.devServer;

base.devServer = (devServerConfig) => {
  const next = baseDevServer ? baseDevServer(devServerConfig) : devServerConfig;
  return {
    ...next,
    allowedHosts: [previewHost, 'localhost', '127.0.0.1'].filter(Boolean),
  };
};

module.exports = base;

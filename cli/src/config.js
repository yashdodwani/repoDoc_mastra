/** CLI configuration management */
import fs from 'fs-extra';
import path from 'path';
import os from 'os';

const CONFIG_DIR = path.join(os.homedir(), '.repodoc');
const CONFIG_FILE = path.join(CONFIG_DIR, 'config.json');

export const config = {
  /**
   * Load configuration from ~/.repodoc/config.json
   */
  async load() {
    try {
      await fs.ensureDir(CONFIG_DIR);
      if (await fs.pathExists(CONFIG_FILE)) {
        const data = await fs.readJson(CONFIG_FILE);
        return data;
      }
    } catch (e) {
      // Ignore errors, return empty config
    }
    return {};
  },

  /**
   * Save configuration to ~/.repodoc/config.json
   */
  async save(cfg) {
    await fs.ensureDir(CONFIG_DIR);
    await fs.writeJson(CONFIG_FILE, cfg, { spaces: 2 });
  },

  /**
   * Get a specific config value
   */
  async get(key) {
    const cfg = await this.load();
    return cfg[key];
  },

  /**
   * Set a specific config value
   */
  async set(key, value) {
    const cfg = await this.load();
    cfg[key] = value;
    await this.save(cfg);
  },

  /**
   * Check if config exists and is valid
   */
  async isValid() {
    const cfg = await this.load();
    return !!(cfg.featherlessApiKey && cfg.orgId && cfg.backendUrl);
  },

  /**
   * Get all config
   */
  async getAll() {
    return await this.load();
  }
};
/** HTTP API client for RepoDoc backend */
import fetch from 'node-fetch';
import { checkConfig } from './commands/init.js';

const DEFAULT_TIMEOUT = 30000;

export async function apiRequest(endpoint, options = {}) {
  const config = await checkConfig();
  const url = `${config.backendUrl}${endpoint}`;
  
  const headers = {
    'Content-Type': 'application/json',
    ...options.headers,
  };
  
  if (config.token) {
    headers['Authorization'] = `Bearer ${config.token}`;
  }
  
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), DEFAULT_TIMEOUT);
  
  try {
    const response = await fetch(url, {
      method: options.method || 'GET',
      headers,
      body: options.body ? JSON.stringify(options.body) : undefined,
      signal: controller.signal,
    });
    
    clearTimeout(timeoutId);
    
    if (!response.ok) {
      const errorText = await response.text();
      throw new Error(`API error ${response.status}: ${errorText}`);
    }
    
    const contentType = response.headers.get('content-type');
    if (contentType && contentType.includes('application/json')) {
      return await response.json();
    }
    return await response.text();
  } catch (error) {
    clearTimeout(timeoutId);
    if (error.name === 'AbortError') {
      throw new Error('Request timeout');
    }
    throw error;
  }
}

export async function validateDiff(diff, orgId) {
  return apiRequest('/api/v1/validate', {
    method: 'POST',
    body: { diff, org_id: orgId },
  });
}

export async function getRules(orgId) {
  return apiRequest(`/api/v1/rules/${orgId}`);
}

export async function getStats(orgId) {
  return apiRequest(`/api/v1/stats/${orgId}`);
}

export async function createOrg(name) {
  return apiRequest('/api/v1/orgs', {
    method: 'POST',
    body: { name },
  });
}

export async function getOrgToken(orgId) {
  return apiRequest(`/api/v1/orgs/${orgId}/token`);
}
import { request, requestBinary } from './client';

/**
 * @typedef {{session_id: string, timezone: string, state: 'empty'|'processing'|'ready'|'failed', latest_job_id: string|null}} Me
 * @typedef {{job_id: string, status: 'queued'|'running'|'ready'|'failed', stage: string, progress: number, message: string, error: {code: string, message: string}|null}} Job
 * @typedef {{video_id: string|null, title: string, channel: string|null, watch_count: number|null, last_watched: string|null}} Citation
 */

/**
 * @param {string} timezone
 * @returns {Promise<{session_id: string, timezone: string}>}
 */
export const createSession = (timezone) => request('POST', '/v1/sessions', { json: { timezone } });

/** @returns {Promise<Me>} */
export const getMe = () => request('GET', '/v1/sessions/me');

/** @returns {Promise<null>} */
export const deleteMe = () => request('DELETE', '/v1/sessions/me');

/**
 * @param {File} file
 * @returns {Promise<{upload_id: string, job_id: string, reused: boolean, stats: object}>}
 */
export function uploadFile(file) {
    const form = new FormData();
    form.append('file', file);
    return request('POST', '/v1/uploads', { form, timeoutMs: 120000 });
}

/**
 * @param {string} jobId
 * @returns {Promise<Job>}
 */
export const getJob = (jobId) => request('GET', `/v1/jobs/${encodeURIComponent(jobId)}`);

/**
 * @param {string} jobId
 * @returns {Promise<Job>}
 */
export const retryJob = (jobId) => request('POST', `/v1/jobs/${encodeURIComponent(jobId)}/retry`);

/** @returns {Promise<{overview: object, persona: object, suggested_questions: string[]}>} */
export const getProfile = () => request('GET', '/v1/profile');

/**
 * @param {string} by
 * @returns {Promise<{by: string, buckets: object[]}>}
 */
export const getStats = (by) => request('GET', `/v1/stats?by=${encodeURIComponent(by)}`);

/**
 * @param {string} message
 * @param {string} clientMsgId
 * @returns {Promise<{message_id: string, answer: string, intent: string, grounding: string, citations: Citation[]}>}
 */
export const sendChat = (message, clientMsgId) =>
    request('POST', '/v1/chat', { json: { message, client_msg_id: clientMsgId }, timeoutMs: 120000 });

/**
 * @param {number} [limit]
 * @returns {Promise<{messages: object[]}>}
 */
export const getMessages = (limit = 50) => request('GET', `/v1/chat/messages?limit=${limit}`);

/**
 * @param {{messageId: string, rating: 1|-1, reason?: string|null, comment?: string|null}} args
 * @returns {Promise<null>}
 */
export const sendFeedback = ({ messageId, rating, reason = null, comment = null }) =>
    request('POST', '/v1/feedback', { json: { message_id: messageId, rating, reason, comment } });

/** @returns {Promise<{db: string, embedder?: string, llm?: string}>} */
export const getReady = () => request('GET', '/readyz');

/** @returns {Promise<{max_upload_mb: number, max_audio_s: number, llm: {model: string}, stt: {engine: string, available: boolean}, tts: {engine: string, voice: string, available: boolean}}>} */
export const getConfig = () => request('GET', '/v1/config');

/**
 * @param {Blob} blob
 * @param {string} filename
 * @returns {Promise<{text: string, duration_s: number, language: string|null}>}
 */
export function transcribeAudio(blob, filename) {
    const form = new FormData();
    form.append('audio', blob, filename);
    return request('POST', '/v1/stt', { form, timeoutMs: 20000 });
}

/** @returns {Promise<{archetype: object, metrics: object, slides: {key: string, data: object, line: string}[], headline: string, captions_source: 'llm'|'template'}>} */
export const getScorecard = () => request('GET', '/v1/scorecard', { timeoutMs: 120000 });

/** @returns {Promise<ArrayBuffer>} PNG bytes of the final card */
export const downloadScorecardPng = () => requestBinary('GET', '/v1/scorecard.png');

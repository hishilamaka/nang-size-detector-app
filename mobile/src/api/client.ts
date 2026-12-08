import type {
  FeedbackRequest,
  HandSide,
  HealthResponse,
  MeasureResponse,
  PhotoType,
  SizeChartResponse,
} from './types';

const DEFAULT_TIMEOUT_MS = 30_000;

export class ApiClientError extends Error {
  public readonly kind: 'network' | 'timeout' | 'http';
  public readonly status?: number;

  constructor(kind: 'network' | 'timeout' | 'http', message: string, status?: number) {
    super(message);
    this.name = 'ApiClientError';
    this.kind = kind;
    this.status = status;
  }
}

export function getApiBaseUrl(): string {
  const raw = process.env.EXPO_PUBLIC_API_URL?.trim();
  if (!raw) {
    return 'http://localhost:8000';
  }
  return raw.replace(/\/+$/, '');
}

async function fetchWithTimeout(
  url: string,
  init: RequestInit = {},
  timeoutMs: number = DEFAULT_TIMEOUT_MS,
): Promise<Response> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);

  try {
    return await fetch(url, { ...init, signal: controller.signal });
  } catch (err) {
    if (err instanceof Error && err.name === 'AbortError') {
      throw new ApiClientError(
        'timeout',
        'The request timed out after 30 seconds. Check that your phone and laptop are on the same Wi-Fi.',
      );
    }
    throw new ApiClientError(
      'network',
      'Could not reach the measurement server. Check your Wi-Fi and EXPO_PUBLIC_API_URL.',
    );
  } finally {
    clearTimeout(timer);
  }
}

async function parseJsonOrThrow<T>(response: Response): Promise<T> {
  if (!response.ok) {
    if (response.status === 413) {
      throw new ApiClientError('http', 'The photo is larger than 10 MB. Please retake a smaller photo.', 413);
    }
    if (response.status === 429) {
      throw new ApiClientError('http', 'Too many requests right now. Please wait a minute and try again.', 429);
    }
    if (response.status === 422) {
      throw new ApiClientError('http', 'Unsupported photo format. Please use a JPEG or PNG image.', 422);
    }
    throw new ApiClientError('http', 'The server had trouble processing this request. Please try again.', response.status);
  }
  return (await response.json()) as T;
}

export async function checkHealth(): Promise<HealthResponse> {
  const res = await fetchWithTimeout(`${getApiBaseUrl()}/api/v1/health`);
  return parseJsonOrThrow<HealthResponse>(res);
}

export async function fetchSizeChart(): Promise<SizeChartResponse> {
  const res = await fetchWithTimeout(`${getApiBaseUrl()}/api/v1/size-chart`);
  return parseJsonOrThrow<SizeChartResponse>(res);
}

export async function measurePhoto(params: {
  mimeType?: string;
  fileName?: string;
  image: Blob;
  hand: HandSide;
  photoType: PhotoType;
  debug?: boolean;
}): Promise<MeasureResponse> {
  const form = new FormData();
  const mime = params.mimeType === 'image/png' ? 'image/png' : 'image/jpeg';
  const name = params.fileName ?? (mime === 'image/png' ? 'hand.png' : 'hand.jpg');

  form.append('image', params.image, name);
  form.append('hand', params.hand);
  form.append('photo_type', params.photoType);
  if (params.debug) {
    form.append('debug', 'true');
  }

  const res = await fetchWithTimeout(`${getApiBaseUrl()}/api/v1/measure`, {
    method: 'POST',
    body: form,
  });
  return parseJsonOrThrow<MeasureResponse>(res);
}

export async function submitFeedback(payload: FeedbackRequest): Promise<void> {
  const res = await fetchWithTimeout(`${getApiBaseUrl()}/api/v1/feedback`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  if (!res.ok && res.status !== 204) {
    throw new ApiClientError('http', 'Could not save size adjustment feedback.', res.status);
  }
}

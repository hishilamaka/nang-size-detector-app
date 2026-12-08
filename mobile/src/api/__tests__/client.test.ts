import assert from 'node:assert/strict';
import test from 'node:test';
import { ApiClientError, checkHealth, measurePhoto, submitFeedback } from '../client.ts';

test('checkHealth parses valid health response', async () => {
  const originalFetch = globalThis.fetch;
  globalThis.fetch = (async () =>
    new Response(JSON.stringify({ status: 'ok', version: '0.1.0' }), {
      status: 200,
      headers: { 'Content-Type': 'application/json' },
    })) as unknown as typeof fetch;

  try {
    const res = await checkHealth();
    assert.deepEqual(res, { status: 'ok', version: '0.1.0' });
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test('measurePhoto handles retake response and friendly HTTP errors', async () => {
  const originalFetch = globalThis.fetch;
  let uploadedImage: FormDataEntryValue | null = null;

  globalThis.fetch = (async (_url: string | URL | Request, init?: RequestInit) => {
    uploadedImage = (init?.body as FormData).get('image');
    return new Response(
      JSON.stringify({
        status: 'retake',
        request_id: 'req-1',
        reason_code: 'NOTE_PARTIAL',
        message: 'The note is cut off. Move it fully into the frame and retake.',
      }),
      { status: 200, headers: { 'Content-Type': 'application/json' } },
    );
  }) as unknown as typeof fetch;

  try {
    const retake = await measurePhoto({
      image: new Blob(['image'], { type: 'image/jpeg' }),
      fileName: 'left_fingers.jpg',
      hand: 'left',
      photoType: 'fingers',
    });
    assert.ok(uploadedImage instanceof Blob);
    assert.equal(uploadedImage.type, 'image/jpeg');
    assert.equal((uploadedImage as File).name, 'left_fingers.jpg');
    assert.equal(retake.status, 'retake');
    if (retake.status === 'retake') {
      assert.equal(retake.reason_code, 'NOTE_PARTIAL');
    }

    globalThis.fetch = (async () => new Response('too big', { status: 413 })) as unknown as typeof fetch;
    await assert.rejects(
      () =>
        measurePhoto({
          image: new Blob(['image'], { type: 'image/jpeg' }),
          hand: 'left',
          photoType: 'fingers',
        }),
      (err: unknown) => err instanceof ApiClientError && err.status === 413,
    );

    globalThis.fetch = (async () => {
      const err = new Error('aborted');
      err.name = 'AbortError';
      throw err;
    }) as unknown as typeof fetch;
    await assert.rejects(
      () => checkHealth(),
      (err: unknown) => err instanceof ApiClientError && err.kind === 'timeout',
    );
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test('submitFeedback posts adjustments and succeeds on 204', async () => {
  const originalFetch = globalThis.fetch;
  let seenBody = '';
  globalThis.fetch = (async (_url: string | URL | Request, init?: RequestInit) => {
    seenBody = String(init?.body ?? '');
    return new Response(null, { status: 204 });
  }) as unknown as typeof fetch;

  try {
    await submitFeedback({
      request_id: 'req-42',
      adjustments: [{ finger: 'index', hand: 'left', from: '4', to: '5' }],
    });
    assert.match(seenBody, /"request_id":"req-42"/);
  } finally {
    globalThis.fetch = originalFetch;
  }
});

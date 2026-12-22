import axios from 'axios';
import './api';

jest.mock('axios', () => {
  const instance = jest.fn();
  instance.interceptors = { response: { use: jest.fn() } };
  const mocked = {
    __instance: instance,
    create: jest.fn(() => instance),
    post: jest.fn(),
  };
  return { __esModule: true, default: mocked };
});

describe('API session refresh interceptor', () => {
  const instance = axios.__instance;
  const rejectedHandler = instance.interceptors.response.use.mock.calls[0][1];

  beforeEach(() => {
    instance.mockReset();
    axios.post.mockReset();
  });

  it('refreshes and retries the original request after a 401', async () => {
    axios.post.mockResolvedValueOnce({ data: { id: 'u-1' } });
    instance.mockResolvedValueOnce({ data: [{ id: 'set-1' }] });
    const config = { url: '/flashcards' };
    await expect(rejectedHandler({ response: { status: 401 }, config })).resolves.toEqual({ data: [{ id: 'set-1' }] });
    expect(axios.post).toHaveBeenCalledWith(expect.stringContaining('/auth/refresh'), {}, { withCredentials: true });
    expect(instance).toHaveBeenCalledWith(config);
  });

  it('does not loop on a second 401 or on a failed refresh', async () => {
    axios.post.mockRejectedValueOnce(new Error('refresh failed'));
    const error = { response: { status: 401 }, config: { url: '/flashcards' } };
    await expect(rejectedHandler(error)).rejects.toBe(error);
    expect(axios.post).toHaveBeenCalledWith(expect.stringContaining('/auth/refresh'), {}, { withCredentials: true });

    axios.post.mockClear();
    const retried = { response: { status: 401 }, config: { url: '/flashcards', _retry: true } };
    await expect(rejectedHandler(retried)).rejects.toBe(retried);
    expect(axios.post).not.toHaveBeenCalled();
  });

  it('does not call refresh for non-401 errors', async () => {
    const error = { response: { status: 500 }, config: { url: '/flashcards' } };
    await expect(rejectedHandler(error)).rejects.toBe(error);
    expect(axios.post).not.toHaveBeenCalled();
  });
});

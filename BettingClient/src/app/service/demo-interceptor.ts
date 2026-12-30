import { HttpErrorResponse, HttpInterceptorFn } from '@angular/common/http';
import { inject } from '@angular/core';
import { throwError } from 'rxjs';
import { ClientConfigService } from './client-config-service';

const DEMO_ERROR = 'This action is not supported in demo mode!';

// endpoints whose response depends on a parameter: the name of the json inside the endpoint's folder
const parameterEndpoints: Record<string, (params: { get(name: string): string | null }) => string | null> = {
  'match': params => params.get('matchID'),
  'admin/match-get': params => params.get('matchID'),
  'results/user': params => params.get('name'),
  'results/match': params => params.get('date') || 'all',
  'group-status': params => params.get('name'),
  // paging the chat always returns an empty list
  'chat': params => params.get('datetime') ? 'newer' : 'all'
};

// GET endpoints which would modify something
const forbiddenEndpoints = [
  'sign-out',
  'admin/match-update',
  'admin/maintenance-set',
  'admin/manual-daily-checker',
  'admin/standings-notification'
];

/** Serves the api from static json files, so the demo does not need any backend. */
export const demoInterceptor: HttpInterceptorFn = (req, next) => {
  const baseURL = inject(ClientConfigService).clientConfig?.endpoint;

  if (!baseURL || !req.url.startsWith(baseURL)) {
    return next(req);
  }

  const endpoint = req.url.slice(baseURL.length);

  if (req.method !== 'GET' || forbiddenEndpoints.includes(endpoint)) {
    return throwError(() => new HttpErrorResponse({ status: 403, url: req.url, error: DEMO_ERROR }));
  }

  const key = parameterEndpoints[endpoint]?.(req.params);
  const file = key ? `${endpoint}/${encodeURIComponent(key)}` : endpoint;

  return next(req.clone({ url: `${baseURL}${file}.json` }));
};

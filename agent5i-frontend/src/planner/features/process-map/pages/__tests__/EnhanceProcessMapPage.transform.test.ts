import { describe, expect, it } from 'vitest';

import { SYNTHETIC_START_ID } from '@/planner/shared/constants/synthetic';
import { transformResponse } from '../EnhanceProcessMapPage';

describe('EnhanceProcessMapPage transformResponse', () => {
  it('maps legacy non-synthetic input nodes to task nodes', () => {
    const transformed = transformResponse({
      name: 'Enhanced',
      nodes: [
        {
          id: 'step_001',
          name: 'Receive Order',
          label: 'Receive Order',
          type: 'input',
        },
      ],
      edges: [],
    });

    expect(transformed.nodes[0]).toMatchObject({
      id: 'step_001',
      label: 'Receive Order',
      type: 'task',
    });
  });

  it('maps synthetic event input nodes to start nodes', () => {
    const transformed = transformResponse({
      name: 'Enhanced',
      nodes: [
        {
          id: SYNTHETIC_START_ID,
          name: 'Start',
          label: 'Start',
          type: 'input',
          kind: 'event',
        },
      ],
      edges: [],
    });

    expect(transformed.nodes[0]).toMatchObject({
      id: SYNTHETIC_START_ID,
      kind: 'event',
      type: 'start',
    });
  });

  it('preserves first and last business labels as activities', () => {
    const transformed = transformResponse({
      name: 'Enhanced',
      nodes: [
        {
          id: 'first_task',
          name: 'Receive Order',
          label: 'Receive Order',
          type: 'default',
          kind: 'activity',
        },
        {
          id: 'last_task',
          name: 'Submit Report',
          label: 'Submit Report',
          type: 'default',
          kind: 'activity',
        },
      ],
      edges: [{ source: 'first_task', target: 'last_task' }],
    });

    expect(transformed.nodes.map((node) => ({
      label: node.label,
      type: node.type,
      kind: node.kind,
    }))).toEqual([
      { label: 'Receive Order', type: 'task', kind: 'activity' },
      { label: 'Submit Report', type: 'task', kind: 'activity' },
    ]);
  });
});

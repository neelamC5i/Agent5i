import { PatternType, PatternRestrictions } from './types';
import { Users, ArrowRight } from 'lucide-react';

export interface PatternDefinition {
  type: PatternType;
  title: string;
  description: string;
  icon: React.ComponentType<{ className?: string }>;
  restrictions: PatternRestrictions;
  examples: string[];
}

export const PATTERN_DEFINITIONS: Record<PatternType, PatternDefinition> = {
  supervisor: {
    type: 'supervisor',
    title: 'Supervisor Pattern',
    description: 'A supervisor agent manages and coordinates multiple worker agents.',
    icon: Users,
    restrictions: {
      maxWorkers: 10,
      requiresSupervisor: true,
      allowsWorkerToWorkerConnections: false,
      connectionRules: [
        'Must have exactly one supervisor agent',
        'Workers can only connect to the supervisor',
        'No direct worker-to-worker connections allowed'
      ],
      description: 'Hierarchical structure with one supervisor managing multiple workers'
    },
    examples: [
      'Data processing pipeline with coordinator',
      'Multi-step analysis with oversight',
      'Content generation with review process'
    ]
  },
  sequential: {
    type: 'sequential',
    title: 'Sequential Pattern',
    description: 'Agents work in a linear sequence, where each agent processes output from the previous one.',
    icon: ArrowRight,
    restrictions: {
      maxWorkers: 20,
      requiresSupervisor: false,
      allowsWorkerToWorkerConnections: true,
      connectionRules: [
        'Agents must be connected in a linear chain',
        'Each agent can have at most one input and one output',
        'No branching or parallel connections allowed'
      ],
      description: 'Linear chain where each agent processes the output of the previous agent'
    },
    examples: [
      'Document processing pipeline',
      'Multi-stage data transformation',
      'Step-by-step content refinement'
    ]
  }
};

export const getPatternDefinition = (patternType: PatternType): PatternDefinition => {
  return PATTERN_DEFINITIONS[patternType];
};
import { BASE_URL } from './config';
import { AgentPattern } from '../(mainPages)/pattern/types';
import { cookieUtils } from '@/lib/cookieUtils';

// Pattern API service
class PatternService {
  private async getAuthHeaders(): Promise<HeadersInit> {
    const accessToken = cookieUtils.get('access-token');
    return {
      'Content-Type': 'application/json',
      'Authorization': accessToken ? `Bearer ${accessToken}` : '',
    };
  }

  private async handleResponse<T>(response: Response): Promise<T> {
    if (!response.ok) {
      let errorMessage = `HTTP ${response.status}`;
      
      try {
        const errorData = await response.json();
        errorMessage += `: ${errorData.message || errorData.detail || 'Unknown error'}`;
      } catch {
        // If JSON parsing fails, use the status text
        errorMessage += `: ${response.statusText}`;
      }
      
      // Handle specific error cases for VM/SSH connectivity
      if (response.status === 0 || !response.status) {
        throw new Error('Unable to connect to the server. Please check if the VM is accessible.');
      }
      
      if (response.status === 502 || response.status === 503 || response.status === 504) {
        throw new Error('Server is temporarily unavailable. Please check the VM connection.');
      }
      
      if (response.status === 401) {
        throw new Error('Authentication failed. Please log in again.');
      }
      
      throw new Error(errorMessage);
    }
    return response.json();
  }

  // Determine the correct endpoint based on pattern type
  private getEndpoint(patternType?: string): string {
    if (patternType === 'sequential') {
      return 'custom_sequential_agents';
    }
    return 'custom_supervisor_agents';
  }

  // Get all patterns (both supervisor and sequential)
  async getPatterns(): Promise<AgentPattern[]> {
    try {
      const headers = await this.getAuthHeaders();
      
      // Fetch both supervisor and sequential patterns
      const [supervisorResponse, sequentialResponse] = await Promise.allSettled([
        fetch(`${BASE_URL}/custom_supervisor_agents`, {
          method: 'GET',
          headers,
        }),
        fetch(`${BASE_URL}/custom_sequential_agents`, {
          method: 'GET',
          headers,
        })
      ]);

      const patterns: AgentPattern[] = [];

      // Handle supervisor patterns
      if (supervisorResponse.status === 'fulfilled' && supervisorResponse.value.ok) {
        const supervisorPatterns = await this.handleResponse<AgentPattern[]>(supervisorResponse.value);
        patterns.push(...supervisorPatterns);
      }

      // Handle sequential patterns
      if (sequentialResponse.status === 'fulfilled' && sequentialResponse.value.ok) {
        const sequentialPatterns = await this.handleResponse<AgentPattern[]>(sequentialResponse.value);
        patterns.push(...sequentialPatterns);
      }

      return patterns;
    } catch (error) {
      console.error('Error fetching patterns:', error);
      throw error;
    }
  }

  // Get pattern by ID
  async getPattern(id: string | number, patternType?: string): Promise<AgentPattern> {
    try {
      const headers = await this.getAuthHeaders();
      
      if (patternType) {
        // If pattern type is known, use the specific endpoint
        const endpoint = this.getEndpoint(patternType);
        const response = await fetch(`${BASE_URL}/${endpoint}/${id}`, {
          method: 'GET',
          headers,
        });
        return this.handleResponse<AgentPattern>(response);
      } else {
        // If pattern type is unknown, try both endpoints
        try {
          const supervisorResponse = await fetch(`${BASE_URL}/custom_supervisor_agents/${id}`, {
            method: 'GET',
            headers,
          });
          if (supervisorResponse.ok) {
            return this.handleResponse<AgentPattern>(supervisorResponse);
          }
        } catch (error) {
          // If supervisor endpoint fails, try sequential endpoint
        }
        
        const sequentialResponse = await fetch(`${BASE_URL}/custom_sequential_agents/${id}`, {
          method: 'GET',
          headers,
        });
        return this.handleResponse<AgentPattern>(sequentialResponse);
      }
    } catch (error) {
      console.error(`Error fetching pattern ${id}:`, error);
      throw error;
    }
  }

  // Create new pattern
  async createPattern(pattern: Omit<AgentPattern, 'id' | 'created_at' | 'updated_at' | 'created_by' | 'created_on' | 'is_deleted'>): Promise<AgentPattern> {
    try {
      const headers = await this.getAuthHeaders();
      const endpoint = this.getEndpoint(pattern.pattern_type);
      
      // Ensure agent_type is included in the payload
      const payload = {
        ...pattern,
        agent_type: pattern.pattern_type === 'sequential' ? 'custom-sequential' : (pattern.agent_type || 'supervisor')
      };
      
      const response = await fetch(`${BASE_URL}/${endpoint}`, {
        method: 'POST',
        headers,
        body: JSON.stringify(payload),
      });
      return this.handleResponse<AgentPattern>(response);
    } catch (error) {
      console.error('Error creating pattern:', error);
      throw error;
    }
  }

  // Update pattern
  async updatePattern(id: string | number, pattern: Partial<AgentPattern>): Promise<AgentPattern> {
    try {
      const headers = await this.getAuthHeaders();
      const endpoint = this.getEndpoint(pattern.pattern_type);
      const response = await fetch(`${BASE_URL}/${endpoint}/${id}`, {
        method: 'PUT',
        headers,
        body: JSON.stringify(pattern),
      });
      return this.handleResponse<AgentPattern>(response);
    } catch (error) {
      console.error(`Error updating pattern ${id}:`, error);
      throw error;
    }
  }

  // Delete pattern
  async deletePattern(id: number | undefined, patternType?: string): Promise<void> {
    try {
      const headers = await this.getAuthHeaders();
      const endpoint = this.getEndpoint(patternType);
      const response = await fetch(`${BASE_URL}/${endpoint}/${id}`, {
        method: 'DELETE',
        headers,
      });
      
      if (!response.ok) {
        const errorText = await response.text();
        throw new Error(`HTTP ${response.status}: ${errorText}`);
      }
    } catch (error) {
      console.error(`Error deleting pattern ${id}:`, error);
      throw error;
    }
  }
}

export const patternService = new PatternService();
export default patternService;
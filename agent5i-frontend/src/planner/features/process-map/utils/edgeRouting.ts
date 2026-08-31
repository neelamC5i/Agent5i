/**
 * Edge Routing Utility for BPMN Process Maps
 * 
 * Provides intelligent orthogonal edge routing with:
 * - Obstacle (node) avoidance
 * - Edge channel allocation to prevent overlaps
 * - Special handling for YES/NO decision branches
 * - Clean separation of parallel edges
 */

import { Position } from '@xyflow/react';

// ============================================================================
// TYPES
// ============================================================================

export interface Waypoint {
  x: number;
  y: number;
}

export interface BoundingBox {
  id: string;
  x: number;
  y: number;
  width: number;
  height: number;
}

export interface HandlePosition {
  x: number;
  y: number;
  position: Position;
}

export type EdgeType = 'yes' | 'no' | 'default';

interface RoutingChannel {
  level: number;
  used: boolean;
  edgeId: string;
}

// Channel allocation tracking
interface ChannelAllocator {
  horizontalChannels: Map<number, RoutingChannel[]>; // Y-level -> channels
  verticalChannels: Map<number, RoutingChannel[]>;   // X-level -> channels
}

// ============================================================================
// CONSTANTS
// ============================================================================

const CHANNEL_SPACING = 20;        // Space between parallel edge channels
const NODE_PADDING = 40;           // Increased padding around nodes for clearer visual separation
const MIN_SEGMENT_LENGTH = 30;     // Minimum length for edge segments
const DECISION_OFFSET_YES = -35;   // Y offset for YES paths (upward bias)
const DECISION_OFFSET_NO = 35;     // Y offset for NO paths (downward bias)

// ============================================================================
// CHANNEL ALLOCATOR
// ============================================================================

/**
 * Creates a new channel allocator for tracking used routing channels
 */
export function createChannelAllocator(): ChannelAllocator {
  return {
    horizontalChannels: new Map(),
    verticalChannels: new Map(),
  };
}

/**
 * Allocates a horizontal channel at a given Y level
 * Returns the actual Y position to use (offset if channel is occupied)
 */
function allocateHorizontalChannel(
  allocator: ChannelAllocator,
  baseY: number,
  edgeId: string,
  edgeType: EdgeType
): number {
  const roundedY = Math.round(baseY / CHANNEL_SPACING) * CHANNEL_SPACING;
  
  if (!allocator.horizontalChannels.has(roundedY)) {
    allocator.horizontalChannels.set(roundedY, []);
  }
  
  const channels = allocator.horizontalChannels.get(roundedY)!;
  
  // Check if this exact channel is free
  const existingChannel = channels.find(c => !c.used || c.edgeId === edgeId);
  if (existingChannel) {
    existingChannel.used = true;
    existingChannel.edgeId = edgeId;
    return roundedY;
  }
  
  // Find an offset channel
  const offset = (channels.length + 1) * CHANNEL_SPACING;
  const newY = edgeType === 'yes' ? roundedY - offset : roundedY + offset;
  
  channels.push({ level: newY, used: true, edgeId });
  return newY;
}

/**
 * Allocates a vertical channel at a given X level
 */
function allocateVerticalChannel(
  allocator: ChannelAllocator,
  baseX: number,
  edgeId: string,
  edgeType: EdgeType
): number {
  const roundedX = Math.round(baseX / CHANNEL_SPACING) * CHANNEL_SPACING;
  
  if (!allocator.verticalChannels.has(roundedX)) {
    allocator.verticalChannels.set(roundedX, []);
  }
  
  const channels = allocator.verticalChannels.get(roundedX)!;
  
  const existingChannel = channels.find(c => !c.used || c.edgeId === edgeId);
  if (existingChannel) {
    existingChannel.used = true;
    existingChannel.edgeId = edgeId;
    return roundedX;
  }
  
  const offset = (channels.length + 1) * CHANNEL_SPACING;
  const newX = edgeType === 'no' ? roundedX + offset : roundedX - offset;
  
  channels.push({ level: newX, used: true, edgeId });
  return newX;
}

// ============================================================================
// COLLISION DETECTION
// ============================================================================

/**
 * Checks if a point is inside any obstacle (with padding)
 */
// eslint-disable-next-line @typescript-eslint/no-unused-vars
function _isPointInObstacle(
  _x: number,
  _y: number,
  _obstacles: BoundingBox[],
  _excludeIds: string[] = []
): boolean {
  return _obstacles.some(obs => {
    if (_excludeIds.includes(obs.id)) return false;
    return (
      _x >= obs.x - NODE_PADDING &&
      _x <= obs.x + obs.width + NODE_PADDING &&
      _y >= obs.y - NODE_PADDING &&
      _y <= obs.y + obs.height + NODE_PADDING
    );
  });
}

/**
 * Checks if a horizontal segment intersects any obstacle
 */
function horizontalSegmentIntersectsObstacle(
  y: number,
  x1: number,
  x2: number,
  obstacles: BoundingBox[],
  excludeIds: string[] = []
): boolean {
  const minX = Math.min(x1, x2);
  const maxX = Math.max(x1, x2);
  
  return obstacles.some(obs => {
    if (excludeIds.includes(obs.id)) return false;
    const obsLeft = obs.x - NODE_PADDING;
    const obsRight = obs.x + obs.width + NODE_PADDING;
    const obsTop = obs.y - NODE_PADDING;
    const obsBottom = obs.y + obs.height + NODE_PADDING;
    
    // Check if horizontal line at y intersects the obstacle
    if (y < obsTop || y > obsBottom) return false;
    if (maxX < obsLeft || minX > obsRight) return false;
    return true;
  });
}

/**
 * Checks if a vertical segment intersects any obstacle
 */
function verticalSegmentIntersectsObstacle(
  x: number,
  y1: number,
  y2: number,
  obstacles: BoundingBox[],
  excludeIds: string[] = []
): boolean {
  const minY = Math.min(y1, y2);
  const maxY = Math.max(y1, y2);
  
  return obstacles.some(obs => {
    if (excludeIds.includes(obs.id)) return false;
    const obsLeft = obs.x - NODE_PADDING;
    const obsRight = obs.x + obs.width + NODE_PADDING;
    const obsTop = obs.y - NODE_PADDING;
    const obsBottom = obs.y + obs.height + NODE_PADDING;
    
    if (x < obsLeft || x > obsRight) return false;
    if (maxY < obsTop || minY > obsBottom) return false;
    return true;
  });
}

/**
 * Find a clear horizontal Y level between two X positions
 */
function findClearHorizontalLevel(
  startY: number,
  x1: number,
  x2: number,
  obstacles: BoundingBox[],
  excludeIds: string[],
  edgeType: EdgeType,
  searchRange: number = 200
): number {
  // Start from the preferred Y and search outward
  const direction = edgeType === 'yes' ? -1 : 1;
  
  for (let offset = 0; offset < searchRange; offset += CHANNEL_SPACING) {
    const testY = startY + (offset * direction);
    if (!horizontalSegmentIntersectsObstacle(testY, x1, x2, obstacles, excludeIds)) {
      return testY;
    }
    
    // Try the opposite direction too
    const testYOpposite = startY - (offset * direction);
    if (offset > 0 && !horizontalSegmentIntersectsObstacle(testYOpposite, x1, x2, obstacles, excludeIds)) {
      return testYOpposite;
    }
  }
  
  return startY; // Fallback
}

/**
 * Find a clear vertical X level between two Y positions
 */
function findClearVerticalLevel(
  startX: number,
  y1: number,
  y2: number,
  obstacles: BoundingBox[],
  excludeIds: string[],
  edgeType: EdgeType,
  searchRange: number = 200
): number {
  const direction = edgeType === 'no' ? 1 : -1;
  
  for (let offset = 0; offset < searchRange; offset += CHANNEL_SPACING) {
    const testX = startX + (offset * direction);
    if (!verticalSegmentIntersectsObstacle(testX, y1, y2, obstacles, excludeIds)) {
      return testX;
    }
    
    const testXOpposite = startX - (offset * direction);
    if (offset > 0 && !verticalSegmentIntersectsObstacle(testXOpposite, y1, y2, obstacles, excludeIds)) {
      return testXOpposite;
    }
  }
  
  return startX; // Fallback
}

// ============================================================================
// ORTHOGONAL PATH CALCULATION
// ============================================================================

/**
 * Calculates an orthogonal (right-angle) path from source to target
 * avoiding obstacles and using allocated channels
 */
export function calculateOrthogonalPath(
  source: HandlePosition,
  target: HandlePosition,
  obstacles: BoundingBox[],
  edgeType: EdgeType,
  edgeId: string,
  allocator: ChannelAllocator,
  sourceNodeId: string,
  targetNodeId: string
): Waypoint[] {
  const waypoints: Waypoint[] = [];
  // Only exclude source/target at connection points, NOT for intermediate segments
  // This ensures edges properly route around all nodes in the middle of the path
  void [sourceNodeId, targetNodeId]; // connectionExcludeIds reserved for future use
  // For intermediate routing, we check ALL obstacles (no exclusions)
  const intermediateExcludeIds: string[] = [];
  
  // Start point
  waypoints.push({ x: source.x, y: source.y });
  
  // Determine routing strategy based on handle positions
  const isSourceRight = source.position === Position.Right;
  const isSourceBottom = source.position === Position.Bottom;
  void source.position; // isSourceLeft, isSourceTop reserved for future use
  
  const isTargetLeft = target.position === Position.Left;
  const isTargetTop = target.position === Position.Top;
  void target.position; // isTargetRight, isTargetBottom reserved for future use
  
  // Calculate the base offset for edge type separation
  const typeOffset = edgeType === 'yes' ? DECISION_OFFSET_YES : 
                     edgeType === 'no' ? DECISION_OFFSET_NO : 0;
  
  // Route based on handle positions - use intermediateExcludeIds to check all obstacles
  if (isSourceRight && isTargetLeft) {
    // Horizontal flow: right to left (most common in LR layout)
    routeRightToLeft(waypoints, source, target, obstacles, intermediateExcludeIds, edgeType, typeOffset, allocator, edgeId);
  } else if (isSourceBottom && isTargetTop) {
    // Vertical flow: bottom to top
    routeBottomToTop(waypoints, source, target, obstacles, intermediateExcludeIds, edgeType, typeOffset, allocator, edgeId);
  } else if (isSourceBottom && isTargetLeft) {
    // Decision NO path: bottom to left (L-shaped or Z-shaped)
    routeBottomToLeft(waypoints, source, target, obstacles, intermediateExcludeIds, edgeType, typeOffset, allocator, edgeId);
  } else if (isSourceRight && isTargetTop) {
    // Decision YES alternative: right to top
    routeRightToTop(waypoints, source, target, obstacles, intermediateExcludeIds, edgeType, typeOffset, allocator, edgeId);
  } else {
    // Fallback: generic routing
    routeGeneric(waypoints, source, target, obstacles, intermediateExcludeIds, edgeType, typeOffset, allocator, edgeId);
  }
  
  // End point
  waypoints.push({ x: target.x, y: target.y });
  
  // Simplify path by removing redundant points
  const simplified = simplifyPath(waypoints);
  
  // Validate and fix any remaining collisions with intermediate nodes
  return validateAndFixPath(simplified, obstacles, edgeType, sourceNodeId, targetNodeId);
}

/**
 * Scans for obstacles between two X positions and returns them sorted by X position
 */
function scanObstaclesInHorizontalPath(
  y: number,
  x1: number,
  x2: number,
  obstacles: BoundingBox[],
  excludeIds: string[]
): BoundingBox[] {
  const minX = Math.min(x1, x2);
  const maxX = Math.max(x1, x2);
  
  const intersecting = obstacles.filter(obs => {
    if (excludeIds.includes(obs.id)) return false;
    const obsLeft = obs.x - NODE_PADDING;
    const obsRight = obs.x + obs.width + NODE_PADDING;
    const obsTop = obs.y - NODE_PADDING;
    const obsBottom = obs.y + obs.height + NODE_PADDING;
    
    // Check if horizontal line at y intersects this obstacle
    if (y < obsTop || y > obsBottom) return false;
    if (maxX < obsLeft || minX > obsRight) return false;
    return true;
  });
  
  // Sort by X position (left to right)
  return intersecting.sort((a, b) => a.x - b.x);
}

/**
 * Routes from right handle to left handle (horizontal primary flow)
 * Uses "scan and avoid" approach to detect and route around all obstacles
 */
function routeRightToLeft(
  waypoints: Waypoint[],
  source: HandlePosition,
  target: HandlePosition,
  obstacles: BoundingBox[],
  excludeIds: string[],
  edgeType: EdgeType,
  typeOffset: number,
  allocator: ChannelAllocator,
  edgeId: string
): void {
  const startX = source.x;
  const startY = source.y;
  const endX = target.x;
  const endY = target.y;
  
  // Direct horizontal connection possible?
  if (Math.abs(startY - endY) < 5 && !horizontalSegmentIntersectsObstacle(startY, startX, endX, obstacles, excludeIds)) {
    // Straight line - no intermediate waypoints needed
    return;
  }
  
  // Check if we can route directly
  if (startX < endX) {
    // Normal left-to-right flow
    // Scan for ALL obstacles along the potential path
    const routeY = startY + typeOffset;
    const obstaclesInPath = scanObstaclesInHorizontalPath(routeY, startX, endX, obstacles, excludeIds);
    
    if (obstaclesInPath.length === 0) {
      // No obstacles - try to find a clear horizontal level
      const clearY = findClearHorizontalLevel(routeY, startX, endX, obstacles, excludeIds, edgeType);
      const allocatedY = allocateHorizontalChannel(allocator, clearY, edgeId, edgeType);
      
      if (Math.abs(allocatedY - startY) > 3) {
        waypoints.push({ x: startX + MIN_SEGMENT_LENGTH, y: startY });
        waypoints.push({ x: startX + MIN_SEGMENT_LENGTH, y: allocatedY });
        waypoints.push({ x: endX - MIN_SEGMENT_LENGTH, y: allocatedY });
        waypoints.push({ x: endX - MIN_SEGMENT_LENGTH, y: endY });
      } else if (Math.abs(startY - endY) > 3) {
        // Need to change Y level at some point
        const midX = (startX + endX) / 2;
        const clearMidX = findClearVerticalLevel(midX, Math.min(startY, endY), Math.max(startY, endY), obstacles, excludeIds, edgeType);
        waypoints.push({ x: clearMidX, y: startY });
        waypoints.push({ x: clearMidX, y: endY });
      }
    } else {
      // Obstacles found - route around them using segmented approach
      // Find a clear Y level that avoids all obstacles
      const clearRouteY = findClearHorizontalLevel(
        routeY + (edgeType === 'yes' ? -50 : 50), 
        startX, 
        endX, 
        obstacles, 
        excludeIds, 
        edgeType,
        300  // Larger search range
      );
      const allocatedY = allocateHorizontalChannel(allocator, clearRouteY, edgeId, edgeType);
      
      // Create segmented path
      waypoints.push({ x: startX + MIN_SEGMENT_LENGTH, y: startY });
      waypoints.push({ x: startX + MIN_SEGMENT_LENGTH, y: allocatedY });
      waypoints.push({ x: endX - MIN_SEGMENT_LENGTH, y: allocatedY });
      if (Math.abs(allocatedY - endY) > 3) {
        waypoints.push({ x: endX - MIN_SEGMENT_LENGTH, y: endY });
      }
    }
  } else {
    // Backwards flow - need to go around
    const extensionX = startX + MIN_SEGMENT_LENGTH * 2;
    const clearExtX = findClearVerticalLevel(extensionX, startY, startY + 150, obstacles, excludeIds, edgeType);
    
    // Extend out from source
    waypoints.push({ x: clearExtX, y: startY });
    
    // Find clear Y level to route around - search a larger range
    const routeY = startY + (edgeType === 'yes' ? -120 : 120) + typeOffset;
    const clearRouteY = findClearHorizontalLevel(routeY, clearExtX, endX - MIN_SEGMENT_LENGTH, obstacles, excludeIds, edgeType, 300);
    
    waypoints.push({ x: clearExtX, y: clearRouteY });
    waypoints.push({ x: endX - MIN_SEGMENT_LENGTH, y: clearRouteY });
    waypoints.push({ x: endX - MIN_SEGMENT_LENGTH, y: endY });
  }
}

/**
 * Routes from bottom handle to top handle (vertical flow)
 * Improved with better obstacle scanning
 */
function routeBottomToTop(
  waypoints: Waypoint[],
  source: HandlePosition,
  target: HandlePosition,
  obstacles: BoundingBox[],
  excludeIds: string[],
  edgeType: EdgeType,
  typeOffset: number,
  allocator: ChannelAllocator,
  edgeId: string
): void {
  const startX = source.x;
  const startY = source.y;
  const endX = target.x;
  const endY = target.y;
  
  // Direct vertical connection?
  if (Math.abs(startX - endX) < 5 && !verticalSegmentIntersectsObstacle(startX, startY, endY, obstacles, excludeIds)) {
    return;
  }
  
  // Calculate intermediate Y position - search for clear level with larger range
  const midY = (startY + endY) / 2 + typeOffset;
  const clearMidY = findClearHorizontalLevel(midY, Math.min(startX, endX), Math.max(startX, endX), obstacles, excludeIds, edgeType, 300);
  const allocatedY = allocateHorizontalChannel(allocator, clearMidY, edgeId, edgeType);
  
  // Find clear X positions for vertical segments
  const startVertX = findClearVerticalLevel(startX, startY, allocatedY, obstacles, excludeIds, edgeType);
  const endVertX = findClearVerticalLevel(endX, allocatedY, endY, obstacles, excludeIds, edgeType);
  
  // First vertical segment
  if (Math.abs(startVertX - startX) > 3) {
    waypoints.push({ x: startX, y: startY + MIN_SEGMENT_LENGTH });
    waypoints.push({ x: startVertX, y: startY + MIN_SEGMENT_LENGTH });
  }
  waypoints.push({ x: startVertX, y: allocatedY });
  
  // Horizontal segment
  if (Math.abs(startVertX - endVertX) > 3) {
    waypoints.push({ x: endVertX, y: allocatedY });
  }
  
  // Final vertical segment approach
  if (Math.abs(endVertX - endX) > 3) {
    waypoints.push({ x: endVertX, y: endY - MIN_SEGMENT_LENGTH });
    waypoints.push({ x: endX, y: endY - MIN_SEGMENT_LENGTH });
  }
}

/**
 * Routes from bottom handle to left handle (L or Z shaped for NO paths)
 * Uses scan and avoid approach for better obstacle avoidance
 */
function routeBottomToLeft(
  waypoints: Waypoint[],
  source: HandlePosition,
  target: HandlePosition,
  obstacles: BoundingBox[],
  excludeIds: string[],
  edgeType: EdgeType,
  typeOffset: number,
  allocator: ChannelAllocator,
  edgeId: string
): void {
  const startX = source.x;
  const startY = source.y;
  const endX = target.x;
  const endY = target.y;
  
  // Go down first - search for a clear level with larger range
  const dropY = startY + MIN_SEGMENT_LENGTH + Math.abs(typeOffset) + 20;
  const clearDropY = findClearHorizontalLevel(dropY, Math.min(startX, endX), Math.max(startX, endX), obstacles, excludeIds, edgeType, 300);
  const allocatedDropY = allocateHorizontalChannel(allocator, clearDropY, edgeId, edgeType);
  
  // Vertical segment down
  waypoints.push({ x: startX, y: allocatedDropY });
  
  // Check if target is to the right
  if (endX > startX) {
    // L-shape going right
    // Find clear X position for the vertical approach to target
    const approachX = endX - MIN_SEGMENT_LENGTH;
    const clearApproachX = findClearVerticalLevel(approachX, allocatedDropY, endY, obstacles, excludeIds, edgeType);
    
    waypoints.push({ x: clearApproachX, y: allocatedDropY });
    if (Math.abs(allocatedDropY - endY) > 3) {
      waypoints.push({ x: clearApproachX, y: endY });
    }
  } else {
    // Need to go left - Z shape
    const routeX = Math.min(startX, endX) - MIN_SEGMENT_LENGTH - 20;
    const clearRouteX = findClearVerticalLevel(routeX, allocatedDropY, endY, obstacles, excludeIds, edgeType, 300);
    
    waypoints.push({ x: clearRouteX, y: allocatedDropY });
    waypoints.push({ x: clearRouteX, y: endY });
  }
}

/**
 * Routes from right handle to top handle
 * Improved with better obstacle scanning
 */
function routeRightToTop(
  waypoints: Waypoint[],
  source: HandlePosition,
  target: HandlePosition,
  obstacles: BoundingBox[],
  excludeIds: string[],
  edgeType: EdgeType,
  typeOffset: number,
  allocator: ChannelAllocator,
  edgeId: string
): void {
  const startX = source.x;
  const startY = source.y;
  const endX = target.x;
  const endY = target.y;
  
  // Go right first, then up/down to reach target
  const extendX = Math.max(endX, startX + MIN_SEGMENT_LENGTH * 2);
  const clearExtendX = findClearVerticalLevel(extendX, Math.min(startY, endY), Math.max(startY, endY), obstacles, excludeIds, edgeType, 300);
  const allocatedExtendX = allocateVerticalChannel(allocator, clearExtendX, edgeId, edgeType);
  
  // Find clear horizontal level for the main routing
  const routeY = startY + typeOffset;
  const clearRouteY = findClearHorizontalLevel(routeY, startX, allocatedExtendX, obstacles, excludeIds, edgeType, 300);
  
  // Horizontal segment from source
  if (Math.abs(clearRouteY - startY) > 3) {
    waypoints.push({ x: startX + MIN_SEGMENT_LENGTH, y: startY });
    waypoints.push({ x: startX + MIN_SEGMENT_LENGTH, y: clearRouteY });
    waypoints.push({ x: allocatedExtendX, y: clearRouteY });
  } else {
    waypoints.push({ x: allocatedExtendX, y: startY });
  }
  
  // Vertical segment to target level
  if (Math.abs((clearRouteY || startY) - endY) > 3) {
    waypoints.push({ x: allocatedExtendX, y: endY - MIN_SEGMENT_LENGTH });
  }
  
  // Connect to target
  if (Math.abs(allocatedExtendX - endX) > 3) {
    waypoints.push({ x: endX, y: endY - MIN_SEGMENT_LENGTH });
  }
}

/**
 * Generic routing fallback
 */
function routeGeneric(
  waypoints: Waypoint[],
  source: HandlePosition,
  target: HandlePosition,
  obstacles: BoundingBox[],
  excludeIds: string[],
  edgeType: EdgeType,
  typeOffset: number,
  // eslint-disable-next-line @typescript-eslint/no-unused-vars
  _allocator: ChannelAllocator,
  // eslint-disable-next-line @typescript-eslint/no-unused-vars
  _edgeId: string
): void {
  const startX = source.x;
  const startY = source.y;
  const endX = target.x;
  const endY = target.y;
  
  // Use a simple L-shaped or S-shaped route
  const midY = (startY + endY) / 2 + typeOffset;
  const clearMidY = findClearHorizontalLevel(midY, Math.min(startX, endX), Math.max(startX, endX), obstacles, excludeIds, edgeType);
  
  // First segment extension from source
  const extendDistance = MIN_SEGMENT_LENGTH;
  let firstX = startX;
  let firstY = startY;
  
  switch (source.position) {
    case Position.Right:
      firstX = startX + extendDistance;
      break;
    case Position.Left:
      firstX = startX - extendDistance;
      break;
    case Position.Bottom:
      firstY = startY + extendDistance;
      break;
    case Position.Top:
      firstY = startY - extendDistance;
      break;
  }
  
  waypoints.push({ x: firstX, y: firstY });
  
  // Route to target level
  if (source.position === Position.Right || source.position === Position.Left) {
    waypoints.push({ x: firstX, y: clearMidY });
    waypoints.push({ x: endX - (target.position === Position.Left ? extendDistance : -extendDistance), y: clearMidY });
    waypoints.push({ x: endX - (target.position === Position.Left ? extendDistance : -extendDistance), y: endY });
  } else {
    waypoints.push({ x: endX, y: firstY });
  }
}

/**
 * Simplifies a path by removing collinear points
 */
function simplifyPath(waypoints: Waypoint[]): Waypoint[] {
  if (waypoints.length <= 2) return waypoints;
  
  const simplified: Waypoint[] = [waypoints[0]];
  
  for (let i = 1; i < waypoints.length - 1; i++) {
    const prev = simplified[simplified.length - 1];
    const curr = waypoints[i];
    const next = waypoints[i + 1];
    
    // Check if curr is on the line between prev and next
    const isCollinearHorizontal = Math.abs(prev.y - curr.y) < 1 && Math.abs(curr.y - next.y) < 1;
    const isCollinearVertical = Math.abs(prev.x - curr.x) < 1 && Math.abs(curr.x - next.x) < 1;
    
    if (!isCollinearHorizontal && !isCollinearVertical) {
      simplified.push(curr);
    }
  }
  
  simplified.push(waypoints[waypoints.length - 1]);
  
  return simplified;
}

// ============================================================================
// PATH VALIDATION AND COLLISION REPAIR
// ============================================================================

/**
 * Validates a path and fixes any segments that collide with intermediate nodes
 * This is the final pass to ensure no edge visually passes through any node
 */
function validateAndFixPath(
  waypoints: Waypoint[],
  obstacles: BoundingBox[],
  edgeType: EdgeType,
  sourceNodeId: string,
  targetNodeId: string
): Waypoint[] {
  if (waypoints.length < 2) return waypoints;
  
  const excludeIds = [sourceNodeId, targetNodeId];
  const fixedPath: Waypoint[] = [waypoints[0]];
  
  for (let i = 0; i < waypoints.length - 1; i++) {
    const p1 = waypoints[i];
    const p2 = waypoints[i + 1];
    
    // Check if this segment collides with any intermediate node
    const collidingObstacle = findCollidingObstacle(p1, p2, obstacles, excludeIds);
    
    if (collidingObstacle) {
      // Insert waypoints to route around the obstacle
      const detourWaypoints = routeAroundObstacle(p1, p2, collidingObstacle, edgeType);
      
      // Add detour points (excluding the start point which is already in fixedPath)
      for (let j = 0; j < detourWaypoints.length; j++) {
        fixedPath.push(detourWaypoints[j]);
      }
    } else if (i < waypoints.length - 2) {
      // No collision, add the end point if not the final segment
      fixedPath.push(p2);
    }
  }
  
  // Always add the final point
  fixedPath.push(waypoints[waypoints.length - 1]);
  
  return simplifyPath(fixedPath);
}

/**
 * Finds the first obstacle that a segment collides with
 */
function findCollidingObstacle(
  p1: Waypoint,
  p2: Waypoint,
  obstacles: BoundingBox[],
  excludeIds: string[]
): BoundingBox | null {
  const isHorizontal = Math.abs(p1.y - p2.y) < 1;
  const isVertical = Math.abs(p1.x - p2.x) < 1;
  
  for (const obs of obstacles) {
    if (excludeIds.includes(obs.id)) continue;
    
    const obsLeft = obs.x - NODE_PADDING;
    const obsRight = obs.x + obs.width + NODE_PADDING;
    const obsTop = obs.y - NODE_PADDING;
    const obsBottom = obs.y + obs.height + NODE_PADDING;
    
    if (isHorizontal) {
      // Horizontal segment at y = p1.y
      const y = p1.y;
      const minX = Math.min(p1.x, p2.x);
      const maxX = Math.max(p1.x, p2.x);
      
      if (y >= obsTop && y <= obsBottom && maxX >= obsLeft && minX <= obsRight) {
        return obs;
      }
    } else if (isVertical) {
      // Vertical segment at x = p1.x
      const x = p1.x;
      const minY = Math.min(p1.y, p2.y);
      const maxY = Math.max(p1.y, p2.y);
      
      if (x >= obsLeft && x <= obsRight && maxY >= obsTop && minY <= obsBottom) {
        return obs;
      }
    } else {
      // Diagonal segment - check if it passes through the obstacle bounding box
      // (shouldn't happen with orthogonal routing, but handle it anyway)
      const minX = Math.min(p1.x, p2.x);
      const maxX = Math.max(p1.x, p2.x);
      const minY = Math.min(p1.y, p2.y);
      const maxY = Math.max(p1.y, p2.y);
      
      if (maxX >= obsLeft && minX <= obsRight && maxY >= obsTop && minY <= obsBottom) {
        return obs;
      }
    }
  }
  
  return null;
}

/**
 * Creates waypoints to route around an obstacle
 */
function routeAroundObstacle(
  p1: Waypoint,
  p2: Waypoint,
  obstacle: BoundingBox,
  edgeType: EdgeType
): Waypoint[] {
  const detour: Waypoint[] = [];
  
  const obsLeft = obstacle.x - NODE_PADDING - 10;
  const obsRight = obstacle.x + obstacle.width + NODE_PADDING + 10;
  const obsTop = obstacle.y - NODE_PADDING - 10;
  const obsBottom = obstacle.y + obstacle.height + NODE_PADDING + 10;
  const obsCenterX = obstacle.x + obstacle.width / 2;
  const obsCenterY = obstacle.y + obstacle.height / 2;
  
  const isHorizontal = Math.abs(p1.y - p2.y) < 1;
  const isVertical = Math.abs(p1.x - p2.x) < 1;
  
  if (isHorizontal) {
    // Route above or below the obstacle
    // Choose direction based on edge type and relative position
    const goAbove = edgeType === 'yes' || p1.y < obsCenterY;
    const detourY = goAbove ? obsTop : obsBottom;
    
    // Determine if we're going left-to-right or right-to-left
    const goingRight = p2.x > p1.x;
    
    if (goingRight) {
      // Go up/down before the obstacle, across the top/bottom, then back to original level
      detour.push({ x: obsLeft, y: p1.y });
      detour.push({ x: obsLeft, y: detourY });
      detour.push({ x: obsRight, y: detourY });
      detour.push({ x: obsRight, y: p2.y });
    } else {
      // Going left
      detour.push({ x: obsRight, y: p1.y });
      detour.push({ x: obsRight, y: detourY });
      detour.push({ x: obsLeft, y: detourY });
      detour.push({ x: obsLeft, y: p2.y });
    }
  } else if (isVertical) {
    // Route left or right of the obstacle
    const goLeft = edgeType === 'yes' || p1.x < obsCenterX;
    const detourX = goLeft ? obsLeft : obsRight;
    
    // Determine if we're going down or up
    const goingDown = p2.y > p1.y;
    
    if (goingDown) {
      detour.push({ x: p1.x, y: obsTop });
      detour.push({ x: detourX, y: obsTop });
      detour.push({ x: detourX, y: obsBottom });
      detour.push({ x: p2.x, y: obsBottom });
    } else {
      detour.push({ x: p1.x, y: obsBottom });
      detour.push({ x: detourX, y: obsBottom });
      detour.push({ x: detourX, y: obsTop });
      detour.push({ x: p2.x, y: obsTop });
    }
  } else {
    // Diagonal - shouldn't happen but handle it
    // Route via the corner that's furthest from the obstacle center
    const cornerX = Math.abs(p1.x - obsCenterX) > Math.abs(p2.x - obsCenterX) ? p1.x : p2.x;
    const cornerY = Math.abs(p1.y - obsCenterY) > Math.abs(p2.y - obsCenterY) ? p1.y : p2.y;
    detour.push({ x: cornerX, y: p1.y });
    detour.push({ x: cornerX, y: cornerY });
    detour.push({ x: p2.x, y: cornerY });
  }
  
  return detour;
}

// ============================================================================
// HELPER FUNCTIONS
// ============================================================================

/**
 * Gets the position of a handle on a node
 */
export function getHandlePosition(
  nodeX: number,
  nodeY: number,
  nodeWidth: number,
  nodeHeight: number,
  handlePosition: Position | string
): HandlePosition {
  let x = nodeX;
  let y = nodeY;
  let position = Position.Right;
  
  // Map string handle IDs to positions
  const handleMap: Record<string, Position> = {
    'right': Position.Right,
    'left': Position.Left,
    'top': Position.Top,
    'bottom': Position.Bottom,
    'yes': Position.Right,      // YES exits right
    'no': Position.Bottom,      // NO exits bottom
    'top-out': Position.Top,
    'left-out': Position.Left,
    'bottom-in': Position.Bottom,
    'right-in': Position.Right,
  };
  
  if (typeof handlePosition === 'string') {
    position = handleMap[handlePosition] || Position.Right;
  } else {
    position = handlePosition;
  }
  
  switch (position) {
    case Position.Right:
      x = nodeX + nodeWidth;
      y = nodeY + nodeHeight / 2;
      break;
    case Position.Left:
      x = nodeX;
      y = nodeY + nodeHeight / 2;
      break;
    case Position.Top:
      x = nodeX + nodeWidth / 2;
      y = nodeY;
      break;
    case Position.Bottom:
      x = nodeX + nodeWidth / 2;
      y = nodeY + nodeHeight;
      break;
  }
  
  return { x, y, position };
}

/**
 * Generates SVG path string from waypoints with smooth rounded corners
 */
export function waypointsToSvgPath(waypoints: Waypoint[]): string {
  if (waypoints.length === 0) return '';
  if (waypoints.length === 1) return `M ${waypoints[0].x} ${waypoints[0].y}`;
  if (waypoints.length === 2) {
    return `M ${waypoints[0].x} ${waypoints[0].y} L ${waypoints[1].x} ${waypoints[1].y}`;
  }
  
  // Use rounded corners for a smoother appearance
  const cornerRadius = 8; // Radius for rounded corners
  
  let path = `M ${waypoints[0].x} ${waypoints[0].y}`;
  
  for (let i = 1; i < waypoints.length - 1; i++) {
    const prev = waypoints[i - 1];
    const curr = waypoints[i];
    const next = waypoints[i + 1];
    
    // Calculate distances to previous and next points
    const distToPrev = Math.sqrt(Math.pow(curr.x - prev.x, 2) + Math.pow(curr.y - prev.y, 2));
    const distToNext = Math.sqrt(Math.pow(next.x - curr.x, 2) + Math.pow(next.y - curr.y, 2));
    
    // Use smaller radius if segments are short
    const radius = Math.min(cornerRadius, distToPrev / 2, distToNext / 2);
    
    if (radius < 2) {
      // If radius is too small, just use straight line
      path += ` L ${curr.x} ${curr.y}`;
      continue;
    }
    
    // Calculate the direction vectors
    const dirFromPrev = {
      x: (curr.x - prev.x) / distToPrev,
      y: (curr.y - prev.y) / distToPrev,
    };
    const dirToNext = {
      x: (next.x - curr.x) / distToNext,
      y: (next.y - curr.y) / distToNext,
    };
    
    // Calculate the start and end points of the curve
    const curveStart = {
      x: curr.x - dirFromPrev.x * radius,
      y: curr.y - dirFromPrev.y * radius,
    };
    const curveEnd = {
      x: curr.x + dirToNext.x * radius,
      y: curr.y + dirToNext.y * radius,
    };
    
    // Draw line to curve start, then quadratic bezier curve through the corner
    path += ` L ${curveStart.x} ${curveStart.y}`;
    path += ` Q ${curr.x} ${curr.y} ${curveEnd.x} ${curveEnd.y}`;
  }
  
  // Draw to the final point
  const lastPoint = waypoints[waypoints.length - 1];
  path += ` L ${lastPoint.x} ${lastPoint.y}`;
  
  return path;
}

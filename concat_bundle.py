#!/usr/bin/env python3
"""
Concatenate transpiled JS files into a single bundle.js
Strategy 3: Transpile + Concatenate
Handles name collisions between three.module.js and source files,
and between source files themselves.
"""
import re
import os

BASE = '/Coze/Drive/火箭/ksp-game'
DIST = os.path.join(BASE, 'dist')

def read_file(path):
    with open(path, 'rb') as f:
        return f.read().decode('utf-8', errors='replace')

def remove_imports(content):
    """Remove all ES module import statements."""
    # Pattern for single-line imports
    content = re.sub(r'^import\s+.*?;\s*$', '', content, flags=re.MULTILINE)
    
    # Pattern for multiline imports: import {\n ... \n} from '...';
    content = re.sub(r'^import\s*\{[^}]*\}\s*from\s*[\'"][^\'"]+[\'"];?\s*$', '', content, flags=re.MULTILINE | re.DOTALL)
    
    # Pattern for import * as X from '...'
    content = re.sub(r'^import\s+\*\s+as\s+\w+\s+from\s*[\'"][^\'"]+[\'"];?\s*$', '', content, flags=re.MULTILINE)
    
    # Pattern for import '...'
    content = re.sub(r'^import\s+[\'"][^\'"]+[\'"];?\s*$', '', content, flags=re.MULTILINE)
    
    return content

def remove_exports(content):
    """Remove export keywords and export blocks."""
    # Remove: export { ... }; (multiline)
    content = re.sub(r'^export\s*\{[^}]*\}\s*;?\s*$', '', content, flags=re.MULTILINE | re.DOTALL)
    
    # Remove: export class X -> class X
    content = re.sub(r'^export\s+(class\s+)', r'\1', content, flags=re.MULTILINE)
    
    # Remove: export const X -> const X
    content = re.sub(r'^export\s+(const\s+)', r'\1', content, flags=re.MULTILINE)
    
    # Remove: export let X -> let X
    content = re.sub(r'^export\s+(let\s+)', r'\1', content, flags=re.MULTILINE)
    
    # Remove: export var X -> var X
    content = re.sub(r'^export\s+(var\s+)', r'\1', content, flags=re.MULTILINE)
    
    # Remove: export function X -> function X
    content = re.sub(r'^export\s+(function\s+)', r'\1', content, flags=re.MULTILINE)
    
    # Remove: export default X
    content = re.sub(r'^export\s+default\s+', '', content, flags=re.MULTILINE)
    
    # Remove: export type { X };
    content = re.sub(r'^export\s+type\s+\{[^}]*\}\s*;?\s*$', '', content, flags=re.MULTILINE | re.DOTALL)
    
    return content

def clean_empty_lines(content):
    """Remove excessive empty lines at the start."""
    return content.lstrip('\n')

def process_three_module():
    """Read three.module.js, extract exports, create THREE object."""
    content = read_file(os.path.join(BASE, 'vendor/three.module.js'))
    
    # Extract the export statement at the end
    export_match = re.search(r'export\s*\{([^}]+)\}\s*;?\s*$', content)
    if not export_match:
        print("WARNING: No export statement found in three.module.js")
        return content
    
    export_list = export_match.group(1)
    symbols = []
    for item in export_list.split(','):
        item = item.strip()
        if not item:
            continue
        if ' as ' in item:
            parts = item.split(' as ')
            symbols.append((parts[0].strip(), parts[1].strip()))
        else:
            symbols.append((item, item))
    
    # Remove the export statement
    content = content[:export_match.start()] + content[export_match.end():]
    
    # Create THREE object
    three_obj_parts = []
    for prop_name, local_name in symbols:
        three_obj_parts.append(f'{prop_name}: {local_name}')
    
    three_obj = 'var THREE = {\n  ' + ',\n  '.join(three_obj_parts) + '\n};\n'
    
    return content + '\n' + three_obj

def rename_symbol(content, old_name, new_name):
    """Rename a symbol (function/class/const/var) and all its references.
    Does NOT rename:
    - Properties accessed via dot: X.old_name (e.g., THREE.old_name)
    - String literals containing old_name
    - Already-renamed versions (new_name)
    """
    # Rename declaration: function old_name -> function new_name
    content = re.sub(rf'\bfunction\s+{old_name}\b', f'function {new_name}', content)
    
    # Rename declaration: class old_name -> class new_name
    content = re.sub(rf'\bclass\s+{old_name}\b', f'class {new_name}', content)
    
    # Rename declaration: const/let/var old_name -> const/let/var new_name
    content = re.sub(rf'\b(const|let|var)\s+{old_name}\b', rf'\1 {new_name}', content)
    
    # Rename constructor calls: new old_name( -> new new_name(
    content = re.sub(rf'\bnew\s+{old_name}\s*\(', f'new {new_name}(', content)
    
    # Rename instanceof: instanceof old_name -> instanceof new_name
    content = re.sub(rf'\binstanceof\s+{old_name}\b', f'instanceof {new_name}', content)
    
    # Rename static method calls: old_name. -> new_name.
    # But NOT if preceded by a dot (e.g., THREE.old_name)
    content = re.sub(rf'(?<!\.)\b{old_name}\.', f'{new_name}.', content)
    
    # Rename function calls: old_name( -> new_name(
    # But NOT if preceded by a dot or by new
    content = re.sub(rf'(?<!\.)(?<!new\s)(?<!new\s\s)\b{old_name}\s*\(', f'{new_name}(', content)
    
    # Rename in export blocks: old_name, or old_name }
    content = re.sub(rf'\b{old_name}(\s*[,}}])', rf'{new_name}\1', content)
    
    # Rename bare references: old_name (not preceded by . and not followed by ( or .)
    # This is for cases like: var x = old_name; or return old_name;
    # Be careful not to rename substrings
    # Only do this if the name is used as a value reference
    # Skip this step to be safe - it might cause false positives
    
    return content

def fix_render_collisions(content):
    """Fix name collisions between render.ts and three.module.js."""
    # Ray -> Ray2 (already handled, but keep for completeness)
    content = rename_symbol(content, 'Ray', 'Ray2')
    
    # smoothstep -> smoothstep2
    content = rename_symbol(content, 'smoothstep', 'smoothstep2')
    
    return content

def fix_starchunk_collisions(content):
    """Fix name collisions between starchunk.ts and data.ts."""
    content = rename_symbol(content, 'GALACTIC_BAR_LENGTH_LY', 'GALACTIC_BAR_LENGTH_LY2')
    content = rename_symbol(content, 'GALACTIC_HALO_RADIUS_LY', 'GALACTIC_HALO_RADIUS_LY2')
    return content

def fix_game_collisions(content):
    """Fix name collisions between game.ts and data.ts."""
    content = rename_symbol(content, 'BIOMES', 'BIOMES2')
    return content

def remove_duplicate_index_code(content):
    """Remove duplicate index.ts entry point code from menu.ts.
    
    menu.ts contains a copy of the index.ts code:
    - var container = document.getElementById("app")
    - var currentGame = null
    - var currentQuality = "high"
    - function startGame(parts) { ... }
    - function enterSpaceCenter() { ... }
    
    This code is duplicated in index.ts, so we remove it from menu.ts.
    Uses marker-based removal to handle nested braces correctly.
    """
    start_marker = 'var container = document.getElementById("app");'
    
    start_idx = content.find(start_marker)
    if start_idx < 0:
        print(f"  WARNING: Could not find duplicate index.ts start marker")
        return content
    
    # Find the end of the duplicate block by looking for the next top-level declaration
    # after the enterSpaceCenter function. We need to find the matching closing brace
    # of enterSpaceCenter() function.
    
    # Strategy: from start_idx, find 'function enterSpaceCenter()' 
    # then track brace depth to find the closing brace
    enter_idx = content.find('function enterSpaceCenter()', start_idx)
    if enter_idx < 0:
        print(f"  WARNING: Could not find enterSpaceCenter in duplicate block")
        # Fallback: remove from start_marker to 'var ModConfigEditor'
        end_marker = 'var ModConfigEditor = class {'
        end_idx = content.find(end_marker, start_idx)
        if end_idx > start_idx:
            removed_len = end_idx - start_idx
            content = content[:start_idx] + content[end_idx:]
            print(f"  Removed duplicate index.ts code (fallback): {removed_len} chars")
        return content
    
    # Find the opening brace of enterSpaceCenter
    brace_start = content.find('{', enter_idx)
    if brace_start < 0:
        print(f"  WARNING: Could not find opening brace of enterSpaceCenter")
        return content
    
    # Track brace depth to find matching closing brace
    depth = 0
    i = brace_start
    while i < len(content):
        if content[i] == '{':
            depth += 1
        elif content[i] == '}':
            depth -= 1
            if depth == 0:
                # Found the closing brace of enterSpaceCenter
                # Remove from start_idx to just after this brace + newline
                end_idx = i + 1
                # Skip trailing whitespace/newlines
                while end_idx < len(content) and content[end_idx] in '\n\r\t ':
                    end_idx += 1
                removed_len = end_idx - start_idx
                content = content[:start_idx] + content[end_idx:]
                print(f"  Removed duplicate index.ts code: {removed_len} chars")
                return content
        i += 1
    
    print(f"  WARNING: Could not find end of duplicate block")
    return content

def main():
    print("=== Building bundle.js via transpile + concatenate ===")
    
    parts = []
    
    # 1. Three.module.js + THREE object
    print("Processing three.module.js...")
    three_content = process_three_module()
    parts.append(f'// === three.module.js ===\n{three_content}')
    print(f"  THREE module: {len(three_content)} chars")
    
    # 2. Source files in dependency order
    file_order = [
        ('t_data.js', 'data.ts', None),
        ('t_physics.js', 'physics.ts', None),
        ('t_render.js', 'render.ts', fix_render_collisions),
        ('t_entities.js', 'entities.ts', None),
        ('t_ui.js', 'ui.ts', None),
        ('t_starchunk.js', 'starchunk.ts', fix_starchunk_collisions),
        ('t_game.js', 'game.ts', fix_game_collisions),
        ('t_menu_clean.js', 'menu.ts', remove_duplicate_index_code),
        ('t_index.js', 'index.ts', None),
    ]
    
    for filename, source_name, collision_fixer in file_order:
        filepath = os.path.join(DIST, filename)
        if not os.path.exists(filepath):
            print(f"  WARNING: {filename} not found, skipping")
            continue
        
        print(f"Processing {source_name}...")
        content = read_file(filepath)
        original_len = len(content)
        
        # Remove imports
        content = remove_imports(content)
        
        # Remove exports
        content = remove_exports(content)
        
        # Apply collision fixes if needed
        if collision_fixer:
            content = collision_fixer(content)
        
        # Clean up
        content = clean_empty_lines(content)
        
        parts.append(f'// === {source_name} ===\n{content}')
        print(f"  {source_name}: {original_len} -> {len(content)} chars")
    
    # Concatenate all parts
    print("\nConcatenating all parts...")
    bundle = '\n\n'.join(parts) + '\n'
    
    # Write to dist/bundle.js
    output_path = os.path.join(DIST, 'bundle.js')
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(bundle)
    
    output_size = os.path.getsize(output_path)
    print(f"\n=== DONE ===")
    print(f"Output: {output_path}")
    print(f"Size: {output_size:,} bytes ({output_size / 1024 / 1024:.1f} MB)")
    
    return output_size

if __name__ == '__main__':
    main()

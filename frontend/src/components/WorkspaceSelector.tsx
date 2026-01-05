import React, { Fragment } from 'react';
import { Menu, Transition } from '@headlessui/react';
import { ChevronDownIcon, FolderIcon } from '@heroicons/react/24/outline';
import { useWorkspace } from '@/hooks/useWorkspace';

export default function WorkspaceSelector() {
  const { workspaces, currentWorkspace, setCurrentWorkspace } = useWorkspace();

  if (workspaces.length === 0) {
    return null;
  }

  return (
    <Menu as="div" className="relative inline-block text-left">
      <div>
        <Menu.Button className="inline-flex items-center px-3 py-2 border border-gray-300 shadow-sm text-sm leading-4 font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500">
          <FolderIcon className="h-4 w-4 mr-2" />
          <span className="max-w-32 truncate">
            {currentWorkspace?.name || 'Select Workspace'}
          </span>
          <ChevronDownIcon className="h-4 w-4 ml-2" />
        </Menu.Button>
      </div>

      <Transition
        as={Fragment}
        enter="transition ease-out duration-100"
        enterFrom="transform opacity-0 scale-95"
        enterTo="transform opacity-100 scale-100"
        leave="transition ease-in duration-75"
        leaveFrom="transform opacity-100 scale-100"
        leaveTo="transform opacity-0 scale-95"
      >
        <Menu.Items className="absolute right-0 z-10 mt-2 w-56 origin-top-right rounded-md bg-white shadow-lg ring-1 ring-black ring-opacity-5 focus:outline-none">
          <div className="py-1">
            {workspaces.map((workspace) => (
              <Menu.Item key={workspace.id}>
                {({ active }) => (
                  <button
                    onClick={() => setCurrentWorkspace(workspace)}
                    className={`${
                      active ? 'bg-gray-100 text-gray-900' : 'text-gray-700'
                    } ${
                      currentWorkspace?.id === workspace.id ? 'bg-blue-50 text-blue-700' : ''
                    } group flex w-full items-center px-4 py-2 text-sm`}
                  >
                    <FolderIcon className="h-4 w-4 mr-3" />
                    <div className="flex-1 text-left">
                      <div className="font-medium truncate">{workspace.name}</div>
                      {workspace.description && (
                        <div className="text-xs text-gray-500 truncate">
                          {workspace.description}
                        </div>
                      )}
                    </div>
                    {currentWorkspace?.id === workspace.id && (
                      <div className="ml-2 h-2 w-2 bg-blue-600 rounded-full"></div>
                    )}
                  </button>
                )}
              </Menu.Item>
            ))}
          </div>
        </Menu.Items>
      </Transition>
    </Menu>
  );
}